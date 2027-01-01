// Watches the server for the maintenance screen (components/ServiceScreen.tsx). The rules are in service.ts.
import { AppState, Platform } from 'react-native';
import { create } from 'zustand';

import { API_URL, KNOWS_POINTS, setDiscoverClosedListener, setTroubleListener } from './api';
import { afterCheck, discoverOpen, nextCheckIn, pointsOn, START, type Answer, type Watch } from './service';
import { useStore } from './store';
import { syncNow } from './sync';

const CHECK_TIMEOUT_MS = 30_000;
const SITE = Platform.OS === 'web' ? '' : 'https://sensea.style'; // every address there answers

export const useService = create<Watch & { dismissed: boolean; discover: boolean }>(() => ({ ...START, dismissed: false, discover: true }));

/** Whether Discover's pages and ways in are shown (switched off and on in the admin panel). */
export const useDiscoverOpen = () => useService((s) => s.discover);

/** "Open the app anyway" while the server is out of reach: what is saved on the phone still works. */
export const openAnyway = () => useService.setState({ dismissed: true });

async function get(url: string, ms: number, headers?: Record<string, string>): Promise<Response> {
  const c = new AbortController();
  const timer = setTimeout(() => c.abort(), ms);
  try {
    return await fetch(url, { signal: c.signal, cache: 'no-store', headers });
  } finally {
    clearTimeout(timer);
  }
}

async function ask(): Promise<Answer> {
  try {
    const res = await get(`${API_URL}/v1/status`, CHECK_TIMEOUT_MS, KNOWS_POINTS);
    if (res.ok) return (await res.json()) as Answer;
    if (res.status < 500) return { maintenance: false, message: { tr: '', en: '' } }; // it answers: an API older than this check
  } catch {}
  return 'unreachable';
}

/** Does the phone's own internet work? Asks our own website, which is served apart from the API. */
async function internetWorks(): Promise<boolean> {
  if (Platform.OS === 'web' && navigator.onLine === false) return false;
  try {
    return (await get(`${SITE}/online?${Date.now()}`, 8000)).status > 0;
  } catch {
    return false;
  }
}

let timer: ReturnType<typeof setTimeout> | null = null;
let checking = false;

async function check() {
  if (checking) return;
  checking = true;
  if (timer) clearTimeout(timer);
  timer = null;
  const startedAt = Date.now();
  const answer = await ask();
  const online = answer !== 'unreachable' || (await internetWorks());
  const before = useService.getState();
  const next = afterCheck(before, answer, online, startedAt, Date.now());
  useService.setState({ ...next, dismissed: next.service.kind === 'down' && before.dismissed, discover: discoverOpen(before.discover, answer) });
  const was = useStore.getState().pointsOn;
  if (pointsOn(was, answer) !== was) useStore.setState({ pointsOn: !was });
  checking = false;
  const wait = nextCheckIn(next);
  if (wait !== null) timer = setTimeout(check, wait);
  if (before.service.kind !== 'ok' && next.service.kind === 'ok') void syncNow(); // send what waited
}

let started = false;

/** Call once at start-up. Checks when the app opens or comes back, and when a request runs into trouble. */
export function watchService() {
  if (started) return;
  started = true;
  setTroubleListener(() => {
    if (timer === null) void check(); // a check is already on its way otherwise
  });
  setDiscoverClosedListener(() => useService.setState({ discover: false }));
  AppState.addEventListener('change', (s) => {
    if (s === 'active') void check();
  });
  void check();
}
