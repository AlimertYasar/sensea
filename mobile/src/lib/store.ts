import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { useSession } from './session';
import type { DidAt, WeekList } from './challenges';
import type { GuestAi } from './consent';
import { fitEntries, normalizeEntry, toggleHeart, withFeedback } from './journal';
import { prune, type Plan } from './planner';
import { bigStorage } from './bigStorage';
import type { CopyChange } from './discover';
import { atHome } from './media';
import { STYLES, stylesFor } from './catalog';
import { inSection } from './styleQuiz';
import type { Age, Coverage, Entry, Fit, FitPref, Locale, OutfitItem, OutfitMode, Style, Tier, WardrobeItem } from './types';

export interface Profile {
  name: string;
  style: Style; // lead style (= styles[0]), kept for older code paths
  styles: Style[]; // 1–3 styles to blend
  fit: Fit; // clothing section: womenswear, menswear or both (unisex)
  /** how much of each style they wear, 0–1 (the style quiz); null = quiz not taken. `styles` = its strongest three */
  styleWeights: Partial<Record<Style, number>> | null;
  /** styles were chosen by hand in Settings: with the section, that completes the profile (backend points.py) */
  stylePicked?: boolean;
  /** preferred cut of tops and bottoms */
  fitPref: FitPref;
  /** how much outfits show (women's section); null = the feeling and the occasion decide */
  coverage: Coverage | null;
  /** optional, set by themselves in Profil > Hesap; only counted in totals, never sent to AI. null = not given */
  age: Age | null;
  /** the getting-to-know-you steps: false = a new account still has to go through them, true = done,
      null = an account from before them (never forced; Bugün shows a card instead) */
  tasteDone: boolean | null;
  /** the "Find your style" card on Bugün was closed */
  locale: Locale | null; // null = follow device
  useWeather: boolean;
  /** location permission was asked on this device (asked on the first outfit, not during the welcome steps) */
  locationAsked: boolean;
  /** "Add a coat or jacket when it's cold?" true / false, null = not answered yet */
  outerwear: boolean | null;
  /** the guest trial was used or skipped on this device: the sign-in screen opens directly */
  trialDone: boolean;
  /** a guest's answer about AI (device only); an account keeps its own */
  guestAi: GuestAi | null;
  /** evening "What do you have tomorrow?" notification (per phone) */
  plannerOn: boolean;
  plannerHour: number;
  plannerMinute: number;
  /** ISO week the free-trial offer was last shown (device only) */
  trialOfferWeek: string | null;
  /** the active store subscription is in its free trial (device only, to count conversions) */
  inTrial: boolean;
  useWardrobe: boolean; // Premium Plus: build outfits from my clothes
  /** how outfits are shown: illustrated pieces, a realistic AI photo, or a photo made from my own clothes */
  outfitMode: OutfitMode;
  ownOnly: boolean; // wardrobe mode: only my own pieces, no suggested one
  appearance: 'dark' | 'light' | 'system';
  avoidColors: string[]; // colour families never to suggest
  avoidTypes: string[]; // garment types never to suggest
  reminderOn: boolean; // daily "how do you feel?" notification
  reminderHour: number;
  reminderMinute: number;
  weeklyOn: boolean; // Sunday evening weekly summary notification
  eveningOn: boolean; // evening "how was today's outfit?" reminder
  /** weekly challenges finished, e.g. "2026-12-07:days3" (week start date : challenge) */
  badges: string[];
  /** this week's challenges, chosen once so they stay the same all week and on every device (lib/challenges.ts) */
  challenge: WeekList | null;
  /** when a plan was last made and pieces last tried on the model (for the challenges) */
  didAt: DidAt;
  onboarded: boolean;
}

interface State {
  installId: string;
  profile: Profile;
  entries: Entry[];
  wardrobe: WardrobeItem[];
  /** "plan tomorrow": one plan per day, up to 7 days ahead (synced as t:<date>) */
  plans: Plan[];
  tier: Tier; // cached; the server always re-checks
  /** what the store said since the app opened (null = nothing yet); `tier` is the higher of this and the account's own */
  storeTier: Tier | null;
  /** points and the new plans are on (the admin's switch), as the server last said; see access.ts */
  pointsOn: boolean;
  hydrated: boolean;
  setProfile: (p: Partial<Profile>) => void;
  setTier: (t: Tier) => void;
  addEntry: (e: Entry) => void;
  /** the heart: saved + liked, or both taken back */
  toggleHeart: (id: string, outfitIndex: number) => void;
  /** take outfits out of "Saved" (the journal entries stay) */
  unsave: (list: { id: string; index: number }[]) => void;
  saveMany: (list: { id: string; index: number }[]) => void;
  setRender: (id: string, outfitIndex: number, uri: string, pieces?: (string | null)[], imageId?: string | null) => void;
  setFeedback: (id: string, outfitIndex: number, v: 'like' | 'dislike' | null) => void;
  setWorn: (id: string, outfitIndex: number) => void;
  /** the evening question was answered (or skipped) for this entry */
  markAsked: (id: string) => void;
  setShareId: (id: string, outfitIndex: number, shareId: string, withPhoto?: boolean) => void;
  /** outfit `outfitIndex` is in Discover as `shareId` (null = taken out) */
  setPublished: (id: string, outfitIndex: number, shareId: string | null) => void;
  /** a share was removed from Discover: its outfit can be shared again */
  forgetPublished: (shareId: string) => void;
  /** what saving, wearing or taking back a Discover outfit changes (lib/discover.ts) */
  applyCopy: (c: CopyChange) => void;
  replaceItem: (
    id: string,
    outfitIndex: number,
    itemIndex: number,
    item: OutfitItem,
    text?: { why?: string | null; why_colors?: string | null; why_pieces?: string | null; tip?: string | null },
  ) => void;
  clearHistory: () => void;
  /** delete some journal entries (synced to the account as deletions) */
  removeEntries: (ids: string[]) => void;
  addWardrobeItem: (w: WardrobeItem) => void;
  updateWardrobeItem: (id: string, patch: Partial<WardrobeItem>) => void;
  removeWardrobeItem: (id: string) => void;
  setPlan: (p: Plan) => void;
  markDid: (what: keyof DidAt) => void;
  removePlan: (date: string) => void;
  /** the outfit for that day's plan was made (journal entry id) */
  markPlanUsed: (date: string, entryId: string) => void;
  /** After signing out: forget this account's data on this device (it stays in the account). */
  wipeAccountData: () => void;
}

/** Outfits taken off this device to make room: not deleted, the account still has them (read by sync.ts). */
export const madeRoom = new Set<string>();
const withRoom = (entries: Entry[]) => {
  const { kept, dropped } = fitEntries(entries);
  dropped.forEach((e) => madeRoom.add(e.id));
  return kept;
};

/** The profile with styles of its own clothing section only. */
export const ownStyles = (p: Profile): Profile => inSection(p, stylesFor(p.fit), STYLES);

/** Notes when outfit `idx` was liked or disliked (just now). */
const stamp = (e: Entry, idx: number): Entry => ({ ...e, fedAt: { ...e.fedAt, [idx]: Date.now() } });

/** The photo's name on the server, or none any more. */
const withId = (ids: Entry['imageIds'], idx: number, id?: string | null): Entry['imageIds'] => {
  const { [idx]: _, ...rest } = ids ?? {};
  return id ? { ...rest, [idx]: id } : Object.keys(rest).length ? rest : undefined;
};

const randomId = () => Math.random().toString(36).slice(2) + Date.now().toString(36);

export const DEFAULT_PROFILE: Profile = {
  name: '',
  style: 'casual',
  styles: ['casual'],
  fit: 'unisex',
  styleWeights: null,
  fitPref: { top: null, bottom: null },
  coverage: null,
  age: null,
  tasteDone: null,
  locale: null,
  useWeather: true, // on by default; the first outfit asks for location and turns it off if refused
  locationAsked: false,
  outerwear: null,
  trialDone: false,
  guestAi: null,
  plannerOn: false,
  plannerHour: 21,
  plannerMinute: 0,
  trialOfferWeek: null,
  inTrial: false,
  useWardrobe: true,
  outfitMode: 'drawing',
  ownOnly: false,
  appearance: 'dark',
  avoidColors: [],
  avoidTypes: [],
  reminderOn: false,
  reminderHour: 8,
  reminderMinute: 0,
  weeklyOn: false,
  eveningOn: false,
  badges: [],
  challenge: null,
  didAt: {},
  onboarded: false,
};

export const useStore = create<State>()(
  persist(
    (set) => ({
      installId: randomId(),
      profile: DEFAULT_PROFILE,
      entries: [],
      wardrobe: [],
      plans: [],
      tier: 'free',
      storeTier: null,
      pointsOn: false,
      hydrated: false,
      setProfile: (p) =>
        set((s) => {
          const next = { ...s.profile, ...p };
          if (p.styles?.length) next.style = p.styles[0];
          else if (p.style) next.styles = [p.style];
          return { profile: ownStyles(next) };
        }),
      setTier: (tier) => {
        // a tier granted to the account by hand wins over a lower store subscription
        const granted = useSession.getState().account?.granted_tier;
        const rank = { free: 0, premium: 1, plus: 2 } as const;
        set({ storeTier: tier, tier: granted && rank[granted] > rank[tier] ? granted : tier });
      },
      addEntry: (e) => set((s) => ({ entries: withRoom([e, ...s.entries]) })),
      toggleHeart: (id, idx) => set((s) => ({ entries: s.entries.map((e) => (e.id === id ? stamp(toggleHeart(e, idx), idx) : e)) })),
      unsave: (list) =>
        set((s) => ({
          entries: s.entries.map((e) => {
            const mine = list.filter((x) => x.id === e.id).map((x) => x.index);
            return mine.reduce((acc, i) => (acc.feedback?.[i] === 'like' ? withFeedback(acc, i, null) : acc), e);
          }),
        })),
      saveMany: (list) =>
        set((s) => ({
          entries: s.entries.map((e) => {
            const mine = list.filter((x) => x.id === e.id).map((x) => x.index);
            return mine.reduce((acc, i) => (acc.feedback?.[i] === 'like' ? acc : stamp(withFeedback(acc, i, 'like'), i)), e);
          }),
        })),
      setRender: (id, idx, uri, pieces, imageId) =>
        set((s) => ({
          entries: s.entries.map((e) =>
            e.id === id
              ? {
                  ...e,
                  renders: { ...(e.renders ?? {}), [idx]: uri },
                  pieces: pieces ? { ...(e.pieces ?? {}), [idx]: pieces } : e.pieces,
                  imageIds: withId(e.imageIds, idx, imageId),
                }
              : e,
          ),
        })),
      setFeedback: (id, idx, v) =>
        set((s) => ({ entries: s.entries.map((e) => (e.id === id ? stamp(withFeedback(e, idx, v), idx) : e)) })),
      setWorn: (id, idx) =>
        set((s) => ({ entries: s.entries.map((e) => (e.id === id ? { ...e, worn: e.worn === idx ? null : idx, wornAt: Date.now() } : e)) })),
      setShareId: (id, idx, sid, withPhoto) =>
        set((s) => ({
          entries: s.entries.map((e) =>
            e.id === id
              ? { ...e, shares: { ...(e.shares ?? {}), [idx]: sid }, sharePhoto: { ...(e.sharePhoto ?? {}), [idx]: !!withPhoto }, sharedAt: Date.now() }
              : e,
          ),
        })),
      setPublished: (id, idx, sid) =>
        set((s) => ({
          entries: s.entries.map((e) => {
            if (e.id !== id) return e;
            const published = { ...(e.published ?? {}) };
            if (sid) published[idx] = sid;
            else delete published[idx];
            return { ...e, published };
          }),
        })),
      forgetPublished: (sid) =>
        set((s) => ({
          entries: s.entries.map((e) =>
            Object.values(e.published ?? {}).includes(sid)
              ? { ...e, published: Object.fromEntries(Object.entries(e.published!).filter(([, v]) => v !== sid)) }
              : e,
          ),
        })),
      applyCopy: ({ add, patch, remove }) =>
        set((s) => {
          if (!add && !patch && !remove) return {};
          const kept = s.entries.filter((e) => e.id !== remove).map((e) => (patch && e.id === patch.id ? patch : e));
          return { entries: withRoom(add ? [add, ...kept] : kept) };
        }),
      markAsked: (id) => set((s) => ({ entries: s.entries.map((e) => (e.id === id ? { ...e, asked: true } : e)) })),
      replaceItem: (id, oi, ii, item, text) =>
        set((s) => ({
          entries: s.entries.map((e) => {
            if (e.id !== id) return e;
            const outfits = e.rec.outfits.map((o, i) =>
              i === oi
                ? {
                    ...o,
                    items: o.items.map((it, j) => (j === ii ? item : it)),
                    why: text?.why || o.why,
                    // the two-part explanation is rewritten with the swap; if it wasn't, drop the stale parts
                    why_colors: text?.why_colors || (text?.why ? null : o.why_colors),
                    why_pieces: text?.why_pieces || (text?.why ? null : o.why_pieces),
                    tip: text?.tip || o.tip,
                  }
                : o,
            );
            const renders = { ...(e.renders ?? {}) };
            delete renders[oi]; // the model photo no longer matches the outfit
            const imageIds = withId(e.imageIds, oi, null);
            // the other pieces' shots still match: keep them, forget only the swapped one
            const pieces = { ...(e.pieces ?? {}) };
            if (pieces[oi]) pieces[oi] = pieces[oi].map((p, j) => (j === ii ? null : p));
            // friends voted on the outfit as it was: the next "ask" makes a new page
            const shares = { ...(e.shares ?? {}) };
            delete shares[oi];
            // the one in Discover stays as it was shared; the changed outfit can be shared again
            const published = { ...(e.published ?? {}) };
            delete published[oi];
            return { ...e, published, rec: { ...e.rec, outfits, uses_wardrobe: outfits.some((o) => o.items.some((x) => x.wardrobe_id)) }, renders, imageIds, pieces, shares };
          }),
        })),
      clearHistory: () => set({ entries: [] }),
      removeEntries: (ids) => set((s) => ({ entries: s.entries.filter((e) => !ids.includes(e.id)) })),
      addWardrobeItem: (w) => set((s) => ({ wardrobe: [w, ...s.wardrobe] })),
      updateWardrobeItem: (id, patch) =>
        set((s) => ({ wardrobe: s.wardrobe.map((w) => (w.id === id ? { ...w, ...patch } : w)) })),
      removeWardrobeItem: (id) => set((s) => ({ wardrobe: s.wardrobe.filter((w) => w.id !== id) })),
      setPlan: (p) =>
        set((s) => ({
          plans: [...prune(s.plans, new Date()).filter((x) => x.date !== p.date), p],
          profile: { ...s.profile, didAt: { ...s.profile.didAt, plan: Date.now() } },
        })),
      markDid: (what) => set((s) => ({ profile: { ...s.profile, didAt: { ...s.profile.didAt, [what]: Date.now() } } })),
      removePlan: (date) => set((s) => ({ plans: s.plans.filter((x) => x.date !== date) })),
      markPlanUsed: (date, entryId) =>
        set((s) => ({ plans: s.plans.map((x) => (x.date === date ? { ...x, entryId, updatedAt: Date.now() } : x)) })),
      wipeAccountData: () =>
        set((s) => ({
          entries: [],
          wardrobe: [],
          plans: [],
          tier: 'free',
          storeTier: null,
          // keep this phone's language and look, and don't show the welcome steps again
          profile: { ...DEFAULT_PROFILE, locale: s.profile.locale, appearance: s.profile.appearance, onboarded: true, trialDone: true },
        })),
    }),
    {
      name: 'sensea-v2',
      version: 21,
      storage: createJSONStorage(() => bigStorage),
      partialize: ({ installId, profile, entries, wardrobe, plans, tier, pointsOn }) => ({ installId, profile, entries, wardrobe, plans, tier, pointsOn }),
      migrate: (persisted: any, from: number) => ({
        ...persisted,
        // v13: one heart = saved + liked (old favourites and likes both become saved; dislikes stay)
        entries: (persisted?.entries ?? []).map(normalizeEntry),
        wardrobe: persisted?.wardrobe ?? [],
        plans: persisted?.plans ?? [],
        tier: persisted?.tier ?? 'free',
        profile: {
          useWardrobe: true,
          outfitMode: 'drawing',
          ownOnly: false, // v21
          appearance: 'dark',
          avoidColors: [],
          avoidTypes: [],
          reminderOn: false,
          reminderHour: 8,
          reminderMinute: 0,
          weeklyOn: false,
          eveningOn: false,
          badges: [],
          challenge: null, // v17: chosen once a week and kept; the badges stay
          didAt: {},
          outerwear: null,
          trialDone: false,
          guestAi: null, // v19
          plannerOn: false,
          plannerHour: 21,
          plannerMinute: 0,
          trialOfferWeek: null,
          inTrial: false,
          // v14: accounts from before the welcome quiz are not sent through it
          fit: 'unisex',
          styleWeights: null,
          fitPref: { top: null, bottom: null },
          coverage: null, // v15
          age: null, // v20
          tasteDone: null,
          // older installs asked for location during the welcome steps
          locationAsked: from < 9,
          ...(persisted?.profile ?? {}),
          // v16: everyone starts in the dark theme; before, "follow the phone" was the default. An explicit light choice stays
          ...(from < 16 && persisted?.profile?.appearance !== 'light' ? { appearance: 'dark' } : {}),
          styles: persisted?.profile?.styles ?? [persisted?.profile?.style ?? 'casual'],
          ageRange: undefined, // v20: asked for another purpose; not taken over into `age`
        },
      }),
      merge: (persisted, current) => {
        const state = { ...current, ...atHome((persisted ?? {}) as Partial<State>) };
        return { ...state, profile: ownStyles(state.profile) };
      },
      onRehydrateStorage: () => () => useStore.setState({ hydrated: true }),
    },
  ),
);

export const newId = randomId;
