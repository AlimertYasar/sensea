import { create } from 'zustand';

import { useSyncStatus } from './sync';

// Opening the app, in two steps:
//   night: the logo breathes on the dark opening screen until the app itself is ready (LaunchScreen)
//   page:  the bottom menu is there and a small grey logo breathes on the empty page until its content has arrived (PageLoader)
export const LAUNCH_MIN_MS = 1400; // night: one full breath, even when everything is ready at once
export const LAUNCH_FADE_MS = 350;
export const LAUNCH_BREATH_MS = 700; // bright -> dim
export const PAGE_BREATH_MS = 500;
const PAGE_MIN_MS = LAUNCH_FADE_MS + PAGE_BREATH_MS * 2; // one full, quicker breath once the night has gone
const PAGE_MAX_MS = 3000; // a sleeping or unreachable server never holds the page back; it fills in later

type Phase = 'night' | 'page' | 'leaving' | 'done';

export const useLaunch = create<{ phase: Phase }>(() => ({ phase: 'night' }));

let tabsOpen = false;
/** The main tabs tell when they are on screen: only they have the second step (not the welcome steps, sign-in or a shared link). */
export function setTabsOpen(open: boolean) {
  tabsOpen = open;
}

/** The account's data has arrived, or cannot be reached right now. */
const settled = () => {
  const s = useSyncStatus.get();
  return s.last > 0 || s.error;
};

/** The night starts to fade: show the page step, then the page. */
export function endNight() {
  if (useLaunch.getState().phase !== 'night') return;
  if (!tabsOpen) return useLaunch.setState({ phase: 'done' });
  useLaunch.setState({ phase: 'page' });
  const leave = () => {
    if (useLaunch.getState().phase !== 'page') return;
    stop();
    clearTimeout(max);
    useLaunch.setState({ phase: 'leaving' });
    setTimeout(() => useLaunch.setState({ phase: 'done' }), LAUNCH_FADE_MS + 50);
  };
  let shown = false;
  const stop = useSyncStatus.subscribe(() => {
    if (shown && settled()) leave();
  });
  const max = setTimeout(leave, PAGE_MAX_MS);
  setTimeout(() => {
    shown = true;
    if (settled()) leave();
  }, PAGE_MIN_MS);
}
