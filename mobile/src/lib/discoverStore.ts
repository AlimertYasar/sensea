import { create } from 'zustand';

import {
  API_URL, discoverBlock, discoverFeed, discoverHide, discoverMark, discoverPublish, discoverRemix, discoverRemove, renameAccount, type FeedPage,
} from './api';
import {
  addPage, feedQuery, isMarked, marked, saveChange, shareDraft, wearChange, type CopyChange, type FeedFilter, type Mark, type Share, type ShareDraft,
} from './discover';
import { resizeToBase64, resizeToPng, savePicture } from './media';
import { reportError } from './monitoring';
import { buildPrefs, styleRequest } from './prefs';
import { updateAccount, useSession } from './session';
import { newId, useStore } from './store';
import type { Entry, Locale, Weather } from './types';
import { getWeather } from './weather';
import { wardrobePayload } from './wear';

// Discover between the server and the screens. The rules are in discover.ts; the shares themselves are kept here once,
// so the feed's card and the detail page always show the same numbers.

interface DiscoverState {
  shares: Record<string, Share>;
  ids: string[];
  more: boolean;
  relax: FeedPage['relax'];
  phase: 'loading' | 'ready' | 'error';
}

export const useDiscover = create<DiscoverState>()(() => ({ shares: {}, ids: [], more: false, relax: [], phase: 'loading' }));

export const putShare = (s: Share) => useDiscover.setState((d) => ({ shares: { ...d.shares, [s.id]: s } }));
const takeOut = (gone: (s: Share) => boolean) =>
  useDiscover.setState((d) => ({ ids: d.ids.filter((id) => !d.shares[id] || !gone(d.shares[id])) }));

let round = 0; // an answer to an older question is thrown away

/** The first page for a filter, or (`next`) the page after what is shown. */
export async function loadFeed(filter: FeedFilter, weather: Weather | null, next = false) {
  const mine = next ? round : ++round;
  if (!next) useDiscover.setState({ phase: 'loading' });
  const { profile } = useStore.getState();
  try {
    const { fit_pref: _cut, ...style } = styleRequest(profile);
    const offset = next ? useDiscover.getState().ids.length : 0;
    const page = await discoverFeed({ ...feedQuery(filter, weather, offset), ...style });
    if (mine !== round) return;
    useDiscover.setState((d) => ({
      shares: { ...d.shares, ...Object.fromEntries(page.shares.map((s) => [s.id, s])) },
      ids: addPage(next ? d.ids : [], page.shares),
      more: page.more,
      relax: page.relax,
      phase: 'ready',
    }));
  } catch (e) {
    if (mine !== round) return;
    // a page that fails keeps what is already shown
    useDiscover.setState(next ? { more: false } : { phase: 'error', ids: [] });
    if (!next) reportError(e);
  }
}

/** Shown at once; put back if the server says no. */
async function press(s: Share, kind: Mark, on: boolean) {
  putShare(marked(s, kind, on));
  try {
    const counts = await discoverMark(s.id, kind, on);
    const now = useDiscover.getState().shares[s.id] ?? s;
    putShare({ ...now, ...counts });
  } catch (e) {
    const now = useDiscover.getState().shares[s.id];
    if (now && isMarked(now, kind) === on) putShare(marked(now, kind, !on));
    throw e;
  }
}

export const like = (s: Share) => press(s, 'like', !s.liked);

/** The pictures are copied to this device in the background, so the outfit stays whole if the share is taken down. */
async function keepPictures(entry: Entry, s: Share) {
  const keep = (name: string, url?: string | null) =>
    url ? savePicture(`${entry.id}-${name}`, url).catch(() => null) : Promise.resolve(null);
  const model = s.image && (await keep('0', publicPicture(s.id, 'model')));
  if (!model) return;
  const pieces = await Promise.all(s.items.map((i, n) => keep(`0-p${n}`, i.image && publicPicture(s.id, `p${n}`))));
  if (useStore.getState().entries.some((e) => e.id === entry.id)) useStore.getState().setRender(entry.id, 0, model, pieces);
}
const publicPicture = (id: string, name: string) => `${API_URL}/v1/discover/media/discover/${id}/${name}.webp`;

function apply(c: CopyChange, s: Share) {
  useStore.getState().applyCopy(c);
  if (c.add && !c.add.renders) void keepPictures(c.add, s);
}

export async function save(s: Share, on: boolean, garment: Record<string, string>) {
  await press(s, 'save', on);
  apply(saveChange(useStore.getState().entries, s, on, garment, newId()), s);
}

export async function wear(s: Share, on: boolean, garment: Record<string, string>) {
  await press(s, 'wear', on);
  apply(wearChange(useStore.getState().entries, s, on, garment, newId()), s);
}

/** Copies taken out of "My outfits" are also taken off the share's count. Quietly: the user's own list is already right. */
export function letGo(entries: Entry[]) {
  for (const e of entries) {
    if (!e.discover || e.discover.kind === 'remix') continue;
    const id = e.discover.id;
    const kinds: Mark[] = e.discover.kind === 'wear' ? ['wear', 'save'] : ['save'];
    for (const kind of kinds) {
      const s = useDiscover.getState().shares[id];
      if (s) putShare(marked(s, kind, false));
      discoverMark(id, kind, false).catch(() => {});
    }
  }
}

export async function showLess(s: Share) {
  await discoverHide(s.id, true);
  takeOut((x) => x.id === s.id);
}

export async function block(s: Share) {
  await discoverBlock(s.id);
  takeOut((x) => !!x.author && x.author === s.author);
}

/** Take one's own share out of Discover, pictures and all. */
export async function removeShare(id: string) {
  await discoverRemove(id);
  takeOut((x) => x.id === id);
  useStore.getState().forgetPublished(id);
}

const small = async (uri: string, png: boolean, width: number) =>
  png ? `data:image/png;base64,${await resizeToPng(uri, width)}` : `data:image/jpeg;base64,${(await resizeToBase64(uri, width, 0.85)).base64}`;

/** What would be shared for this outfit now (the preview and the upload are made from the same draft). */
export function draftFor(entry: Entry, index: number, named: boolean, locale: Locale): ShareDraft | null {
  const { profile, wardrobe } = useStore.getState();
  return shareDraft(entry, index, {
    fit: profile.fit,
    styles: profile.styles,
    locale,
    named,
    cutouts: Object.fromEntries(wardrobe.flatMap((w) => (w.cutoutUri ? [[w.id, w.cutoutUri]] : []))),
  });
}

/** The name others would see (the same one Profile shows). */
export const shownName = () => (useStore.getState().profile.name || useSession.getState().account?.name || '').trim();

/** Shares the outfit. A picture that can't be read any more is left out: the piece is drawn instead. */
export async function publish(entry: Entry, index: number, draft: ShareDraft) {
  const items = await Promise.all(
    draft.items.map(async ({ image, ...i }) => {
      if (!image) return i;
      try {
        return { ...i, image: await small(image, i.own, 480) };
      } catch {
        return i;
      }
    }),
  );
  // the server signs with the account's name: bring it in step with the one shown in the app
  const { account } = useSession.getState();
  const name = shownName();
  if (draft.named && account && name !== account.name) updateAccount(await renameAccount(name));
  const image = draft.image ? await small(draft.image, false, 720).catch(() => undefined) : undefined;
  const r = await discoverPublish({ ...draft, items, image });
  useStore.getState().setPublished(entry.id, index, r.id);
  return r;
}

/** "Build it from my wardrobe": the same look from the user's own pieces, as a new outfit. Returns its id. */
export async function remix(s: Share, locale: Locale): Promise<string> {
  const { profile, wardrobe, entries, installId, addEntry } = useStore.getState();
  const weather = profile.useWeather ? await getWeather(false) : null;
  const { fit_pref } = styleRequest(profile) as { fit_pref?: typeof profile.fitPref };
  const rec = await discoverRemix(
    s.id,
    {
      wardrobe: wardrobePayload(wardrobe, entries),
      fit: profile.fit,
      locale,
      ...(weather ? { weather } : {}),
      prefs: buildPrefs(entries, profile),
      ...(fit_pref ? { fit_pref } : {}),
    },
    installId,
  );
  const id = rec.id || newId();
  addEntry({
    id,
    createdAt: Date.now(),
    text: '',
    occasion: s.occasion,
    style: s.styles[0] ?? profile.style,
    ...(weather ? { weather } : {}),
    rec,
    favorite: null,
    mode: 'wardrobe',
    discover: { id: s.id, kind: 'remix', mood: s.emotions[0]?.key ?? rec.dominant },
  });
  return id;
}
