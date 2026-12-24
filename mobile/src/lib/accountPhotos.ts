// Keeps the realistic outfit pictures of this device and the account in step, after the entries were synced (sync.ts).
// The account keeps a picture for a week, or for as long as its outfit is hearted; then it goes here as well.
import AsyncStorage from '@react-native-async-storage/async-storage';

import { ApiError, listPhotos, photoHeaders, photoUrl, removePhoto, sendPhoto } from './api';
import { deleteLocal, resizeToBase64, savePicture } from './media';
import { hasNews, lookOf, photoSig, planPhotos, type Known, type RemotePhoto, type Spot } from './photoSync';
import { getToken } from './session';
import { useStore } from './store';
import type { Entry } from './types';

const KEY = 'sensea.photos';
const EVERY_MS = 10 * 60_000;
let known: Record<string, Known> | null = null;
let asked = 0;
let running: Promise<void> | null = null;
const unreadable = new Set<string>(); // files that could not be read since the app opened: don't try them over and over

const save = () => AsyncStorage.setItem(KEY, JSON.stringify(known ?? {})).catch(() => {});

async function load() {
  if (known) return known;
  try {
    known = JSON.parse((await AsyncStorage.getItem(KEY)) ?? '{}');
  } catch {}
  return (known ??= {});
}

const now = (s: Spot) => useStore.getState().entries.find((e) => e.id === s.entry.id);

/** Changes one entry if its outfit and picture are still what the plan saw. Returns the new entry. */
function change(s: Spot, quietly: (f: () => void) => void, make: (e: Entry) => Entry): Entry | null {
  const e = now(s);
  if (!e || !e.rec.outfits[s.index] || lookOf(e.rec.outfits[s.index]) !== s.look || photoSig(e, s.index) !== s.sig) return null;
  const next = make(e);
  quietly(() => useStore.setState((st) => ({ entries: st.entries.map((x) => (x.id === e.id ? next : x)) })));
  for (const uri of [e.renders?.[s.index], ...(e.pieces?.[s.index] ?? [])]) if (uri) deleteLocal(uri);
  return next;
}

async function upload(s: Spot) {
  const small = async (uri: string, width: number) => `data:image/jpeg;base64,${(await resizeToBase64(uri, width, 0.85)).base64}`;
  const pieces = await Promise.all((s.entry.pieces?.[s.index] ?? []).slice(0, 8).map((u) => (u ? small(u, 640).catch(() => null) : null)));
  const image = await small(s.entry.renders![s.index], 768);
  const { id } = await sendPhoto({ entry: s.entry.id, index: s.index, look: s.look, image, pieces });
  known![s.key] = { id, sig: s.sig, look: s.look };
}

async function download(s: Spot, r: RemotePhoto, quietly: (f: () => void) => void) {
  const get = (name: string) => savePicture(`${s.entry.id}-${s.index}-${name}-${r.id}`, photoUrl(r.id, name), photoHeaders());
  const [model, ...pieces] = await Promise.all([get('model'), ...r.pieces.map((p, n) => (p ? get(`p${n}`) : null))]);
  const next = change(s, quietly, (e) => ({
    ...e,
    renders: { ...e.renders, [s.index]: model! },
    pieces: pieces.length ? { ...e.pieces, [s.index]: pieces } : e.pieces,
  }));
  if (next) known![s.key] = { id: r.id, sig: photoSig(next, s.index), look: s.look };
}

async function round(quietly: (f: () => void) => void) {
  const token = getToken();
  const mine = () => !!token && getToken() === token; // signed out meanwhile: stop
  await load();
  const news = hasNews(useStore.getState().entries.filter((e) => !unreadable.has(e.id)), known!);
  if (!mine() || (!news && Date.now() - asked < EVERY_MS)) return;
  const { on, photos } = await listPhotos();
  if (!on || !mine()) return;
  asked = Date.now();
  const plan = planPhotos(useStore.getState().entries, photos, known!);

  for (const s of plan.drop) {
    change(s, quietly, (e) => {
      const { [s.index]: _r, ...renders } = e.renders ?? {};
      const { [s.index]: _p, ...pieces } = e.pieces ?? {};
      return { ...e, renders, pieces };
    });
    delete known![s.key];
  }
  for (const r of plan.forget) await removePhoto(r.entry, r.index);
  // what the person sees first comes first: entries are newest first
  for (const { spot, remote } of plan.download) {
    if (!mine()) return;
    try {
      await download(spot, remote, quietly);
      await save();
    } catch {
      asked = 0; // the rest may still work; this one is tried again at the next sync
    }
  }
  for (const s of plan.upload) {
    if (!mine()) return;
    if (unreadable.has(s.entry.id)) continue;
    try {
      await upload(s);
      await save();
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.code === 'gone' || e.code === 'invalid') continue;
        throw e; // offline, or today's limit: go on later
      }
      unreadable.add(s.entry.id);
      const r = photos.find((x) => !x.gone && x.entry === s.entry.id && x.index === s.index && x.look === s.look);
      if (r) await download(s, r, quietly).catch(() => {}); // our file is lost, the account still has it
    }
  }
  if (mine()) await save();
}

/** `quietly` runs a store change that is not a change of the person's (it isn't synced back). Never throws. */
export function syncPhotos(quietly: (f: () => void) => void): Promise<void> {
  running ??= round(quietly)
    .catch(() => {})
    .finally(() => {
      running = null;
    });
  return running;
}

/** Signed out: the next account starts from nothing. */
export async function resetPhotos() {
  known = {};
  asked = 0;
  unreadable.clear();
  await save();
}
