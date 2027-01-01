// What is left of the plan, as the server last said (kept in memory only). Asked by itself while Profile is open.
import { useIsFocused } from 'expo-router';
import { useEffect, useState } from 'react';
import { AppState } from 'react-native';
import { create } from 'zustand';

import { getMe, whenSpent } from './api';
import { askIn, rightsPanel, type Me, type RightsPanel } from './rights';
import { getToken, useSession } from './session';
import { useStore } from './store';
import type { Tier } from './types';
import { useNow } from './useNow';

interface RightsState {
  /** the session the rest belongs to; another account starts from nothing */
  token: string | null;
  me: Me | null;
  askedAt: number;
  /** the plan this app knew of when it asked */
  askedFor: Tier | null;
  asking: boolean;
  failed: boolean;
  /** a right was used since */
  spent: boolean;
}

const NOTHING: RightsState = { token: null, me: null, askedAt: 0, askedFor: null, asking: false, failed: false, spent: false };
const useRightsStore = create<RightsState>()(() => NOTHING);

whenSpent(() => useRightsStore.setState({ spent: true }));

async function ask(token: string, tier: Tier) {
  const s = useRightsStore.getState();
  if (s.asking && s.token === token) return;
  useRightsStore.setState({ ...(s.token === token ? s : NOTHING), token, askedAt: Date.now(), askedFor: tier, asking: true, spent: false });
  const me = await getMe(useStore.getState().installId).catch(() => null);
  if (getToken() !== token || useRightsStore.getState().token !== token) return; // signed out meanwhile
  // no answer: the last known numbers stay, and it is asked again a minute later
  useRightsStore.setState(me ? { me, asking: false, failed: false } : { asking: false, failed: true });
}

/** The panel in Profile, read again when the screen or the app opens and after something was used. */
export function useRights(): { panel: RightsPanel; inviteOffer: boolean } {
  const all = useRightsStore();
  const token = useSession((s) => s.token);
  const tier = useStore((s) => s.tier);
  const pointsOn = useStore((s) => s.pointsOn);
  const focused = useIsFocused();
  const now = useNow();
  const [active, setActive] = useState(AppState.currentState !== 'background');
  useEffect(() => {
    const sub = AppState.addEventListener('change', (s) => setActive(s === 'active'));
    return () => sub.remove();
  }, []);

  const s = all.token === token ? all : NOTHING;
  const stale = s.spent || s.failed || s.askedFor !== tier;
  const { askedAt, asking } = s;
  useEffect(() => {
    if (!token || !focused || !active || asking) return;
    const wait = askIn(askedAt, Date.now(), stale);
    if (wait === null) return;
    const id = setTimeout(() => void ask(token, tier), wait);
    return () => clearTimeout(id);
  }, [token, tier, focused, active, asking, askedAt, stale]);

  return { panel: rightsPanel(tier, s.me, !s.failed && (s.asking || stale), now.getTime(), pointsOn), inviteOffer: s.me?.invite_offer === true };
}
