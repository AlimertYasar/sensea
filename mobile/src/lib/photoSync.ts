// Which outfit pictures to send to the account, fetch from it or let go of. Pure (tests/photoSync.test.mjs);
// the doing is in accountPhotos.ts.
import { isSaved } from './journal.ts'; // with its ending: `node --test` needs it
import type { Entry, Outfit } from './types';

/** A picture set in the account. `gone`: its week ended without a heart, only this note is left. */
export interface RemotePhoto {
  id: string;
  entry: string;
  index: number;
  look: string;
  pieces: boolean[];
  gone: boolean;
}

/** What this device last had in common with the account for one outfit: the account's id, our files, the outfit shown. */
export interface Known {
  id: string;
  sig: string;
  look: string;
}

export interface Spot {
  key: string;
  entry: Entry;
  index: number;
  look: string;
  /** our files; '' = no picture here */
  sig: string;
}

export interface PhotoPlan {
  upload: Spot[];
  download: { spot: Spot; remote: RemotePhoto }[];
  /** remove the picture from this device */
  drop: Spot[];
  /** the account's picture shows an outfit that has changed since */
  forget: RemotePhoto[];
}

function hash(s: string): string {
  let a = 5381;
  let b = 52711;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    a = ((a * 33) ^ c) >>> 0;
    b = ((b * 31) ^ c) >>> 0;
  }
  return a.toString(36) + b.toString(36);
}

/** The outfit a picture shows: a swapped piece makes it another one. */
export const lookOf = (o: Pick<Outfit, 'items'>) => hash(o.items.map((i) => `${i.type}|${i.color_hex}|${i.wardrobe_id ?? ''}${i.pattern ? `|${i.pattern}` : ''}`).join('~'));

// a file by its name (the folder moves when the app is updated); an inline picture (web) by its size and a few letters
const uriSig = (uri: string) => (uri.startsWith('data:') ? `${uri.length}:${uri.substr(uri.length >> 1, 24)}` : uri.slice(uri.lastIndexOf('/') + 1));

export function photoSig(entry: Pick<Entry, 'renders' | 'pieces'>, index: number): string {
  const model = entry.renders?.[index];
  if (!model) return '';
  return hash([model, ...(entry.pieces?.[index] ?? [])].map((u) => (u ? uriSig(u) : '-')).join('~'));
}

export function spots(entries: Entry[]): Spot[] {
  return entries.flatMap((entry) =>
    entry.rec.outfits.map((o, index) => ({ key: `${entry.id}:${index}`, entry, index, look: lookOf(o), sig: photoSig(entry, index) })),
  );
}

/** Is there a picture here the account may not have? (worth asking the account now) */
export const hasNews = (entries: Entry[], known: Record<string, Known>) => spots(entries).some((s) => s.sig && known[s.key]?.sig !== s.sig);

export function planPhotos(entries: Entry[], remote: RemotePhoto[], known: Record<string, Known>): PhotoPlan {
  const plan: PhotoPlan = { upload: [], download: [], drop: [], forget: [] };
  const theirs = new Map(remote.map((r) => [`${r.entry}:${r.index}`, r]));
  for (const spot of spots(entries)) {
    const r = theirs.get(spot.key);
    const live = r && !r.gone ? r : undefined;
    const k = known[spot.key];
    if (spot.sig && k?.sig !== spot.sig) {
      plan.upload.push(spot); // new here, or drawn again
    } else if (spot.sig && k) {
      if (k.look !== spot.look) {
        // the outfit was changed on another device: our picture shows the old one
        if (live?.look === spot.look) plan.download.push({ spot, remote: live });
        else plan.drop.push(spot);
      } else if (r?.gone) {
        // hearted here before the account heard of it: keep it after all
        if (isSaved(spot.entry, spot.index)) plan.upload.push(spot);
        else plan.drop.push(spot);
      } else if (!live) plan.upload.push(spot);
      else if (live.id !== k.id && live.look === spot.look) plan.download.push({ spot, remote: live }); // drawn again elsewhere
    } else if (live) {
      if (live.look === spot.look) plan.download.push({ spot, remote: live });
      else plan.forget.push(live);
    }
  }
  return plan;
}
