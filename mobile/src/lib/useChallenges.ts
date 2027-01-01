import { useEffect, useMemo, useSyncExternalStore } from 'react';

import { useWardrobeOpen, wardrobeOpen } from './access';
import { getMe } from './api';
import {
  badgeStats, challengesOf, chooseWeek, freshBadges, isDue, outOfReach, replaceGoals, weekId, type World,
} from './challenges';
import { track } from './monitoring';
import { getToken, useSession } from './session';
import { useDiscoverOpen, useService } from './serviceWatch';
import { useStore } from './store';
import { useSyncStatus } from './sync';
import { within } from './timeout';
import { useNow } from './useNow';

/** This week's challenges as kept in the profile; an empty list until they are chosen (a moment after the app opens). */
export function useChallenges() {
  const entries = useStore((s) => s.entries);
  const wardrobe = useStore((s) => s.wardrobe);
  const badges = useStore((s) => s.profile.badges);
  const challenge = useStore((s) => s.profile.challenge);
  const didAt = useStore((s) => s.profile.didAt);
  const now = useNow();
  const due = isDue(challenge, now);
  const list = useMemo(
    () => (due || !challenge ? [] : challengesOf(challenge, badges, entries, wardrobe, didAt)),
    [due, challenge, badges, entries, wardrobe, didAt],
  );
  const stats = useMemo(() => badgeStats(badges), [badges]);
  return { week: due ? null : challenge, list, done: list.filter((c) => c.done).length, badges, ...stats };
}

/** The account was read since the app opened, or can't be now: another device may already have chosen this week's list. */
const inStep = () => {
  if (!getToken()) return true;
  const { last, owner, error } = useSyncStatus.get();
  return error || (last > 0 && owner === useSession.getState().account?.id);
};

const ASK_AGAIN_MS = 10 * 60_000;
let busy = false;
let asked = 0; // when the server last said the plan is still running

/** Chooses the list when a week begins, and replaces what can't be done any more once Premium Plus has ended. */
async function settle() {
  if (busy || !inStep()) return;
  const read = () => {
    const s = useStore.getState();
    const { challenge, badges, didAt } = s.profile;
    const due = isDue(challenge, new Date());
    const { discover } = useService.getState();
    const now = !due && challenge ? challengesOf(challenge, badges, s.entries, s.wardrobe, didAt) : [];
    const gone = challenge ? outOfReach(challenge, now, { plus: wardrobeOpen(s), discover }) : [];
    const shut = challenge ? outOfReach(challenge, now, { plus: true, discover }) : []; // whatever the plan
    return { s, due, gone, shut, discover, saved: { badges, challenge, didAt } };
  };
  const first = read();
  if (!first.due && !first.shut.length && (!first.gone.length || Date.now() - asked < ASK_AGAIN_MS)) return;
  busy = true;
  try {
    // the plan as the server sees it: this device may not know about a subscription bought on another one
    const token = getToken();
    const me = token ? await within(getMe(first.s.installId), 8000).catch(() => null) : null;
    if (getToken() !== token) return;
    const { s, due, gone, shut, discover, saved } = read(); // the account's own list may have arrived meanwhile
    const world: World = {
      entries: s.entries,
      wardrobe: s.wardrobe,
      plans: s.plans,
      wardrobeOpen: wardrobeOpen({ tier: me?.tier ?? s.tier, pointsOn: s.pointsOn }),
      eveningOn: s.profile.eveningOn,
      avoidColors: s.profile.avoidColors,
      tryonsLeft: me?.tryons_left ?? null,
      discover,
      now: new Date(),
    };
    if (due) s.setProfile({ challenge: chooseWeek(world, saved) });
    else if (gone.length) {
      const stillPlus = token && me?.tier !== 'free' && me?.tier !== 'premium'; // or no answer
      if (stillPlus) asked = Date.now();
      const out = stillPlus ? shut : gone;
      if (out.length) s.setProfile({ challenge: replaceGoals(saved.challenge!, out, world, saved) });
    }
  } finally {
    busy = false;
  }
}

/** Keeps the list and the badges up to date. Lives in the main tabs, which stay open under every other page. */
export function useKeepChallenges() {
  const { week, list } = useChallenges();
  const open = useWardrobeOpen();
  const now = useNow();
  const today = weekId(now);
  const discover = useDiscoverOpen();
  const sync = useSyncExternalStore(useSyncStatus.subscribe, useSyncStatus.get, useSyncStatus.get);
  useEffect(() => {
    void settle();
  }, [today, open, week, discover, sync.last, sync.error, sync.owner]);

  useEffect(() => {
    if (!week) return;
    const { profile, setProfile } = useStore.getState();
    const fresh = freshBadges(week, list, profile.badges);
    if (!fresh.length) return;
    setProfile({ badges: [...profile.badges, ...fresh] });
    fresh.forEach(() => track('challenge_done'));
  }, [week, list]);
}
