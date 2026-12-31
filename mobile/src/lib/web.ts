import { Platform } from 'react-native';

import { API_URL } from './api';

/** Helpers for the website build (Expo web). All of them are no-ops on iOS/Android apps. */
export const isWeb = Platform.OS === 'web';

function nav(): (Navigator & { standalone?: boolean }) | undefined {
  return typeof navigator === 'undefined' ? undefined : (navigator as Navigator & { standalone?: boolean });
}

/** Opened from the home screen icon (installed web app) rather than a browser tab. */
export function isStandalone(): boolean {
  if (!isWeb || typeof window === 'undefined') return false;
  return !!nav()?.standalone || window.matchMedia?.('(display-mode: standalone)').matches === true;
}

/** iPhone / iPad Safari, where "Add to Home Screen" lives in the Share menu. */
export function isIosBrowser(): boolean {
  const ua = nav()?.userAgent ?? '';
  const iPadOS = ua.includes('Macintosh') && (nav()?.maxTouchPoints ?? 0) > 1;
  return isWeb && (/iPhone|iPad|iPod/.test(ua) || iPadOS);
}

/**
 * The API may sleep when idle (Render free plan) and needs up to a minute to wake.
 * Ping it as soon as the site opens so it is usually awake by the time someone taps "Create".
 */
export function warmUpApi(): void {
  if (!isWeb) return;
  fetch(`${API_URL}/health`, { method: 'GET', mode: 'cors' }).catch(() => {});
}

/** Space works on choices, ticks, switches and tabs as on a button: react-native-web only handles Enter there. */
export function spacePresses(): void {
  if (!isWeb || typeof document === 'undefined') return;
  document.addEventListener('keydown', (e) => {
    const el = e.target as HTMLElement | null;
    if (e.key !== ' ' || e.defaultPrevented || !el || !/^(radio|checkbox|switch|tab)$/.test(el.getAttribute?.('role') ?? '')) return;
    e.preventDefault(); // the page would scroll
    if (!e.repeat) el.click();
  });
}

const HINT_KEY = 'sensea-install-hint-dismissed';

export function installHintDismissed(): boolean {
  try {
    return globalThis.localStorage?.getItem(HINT_KEY) === '1';
  } catch {
    return true;
  }
}

export function dismissInstallHint(): void {
  try {
    globalThis.localStorage?.setItem(HINT_KEY, '1');
  } catch {}
}

/** Chrome / Edge / Android: the browser's own install prompt, captured so we can offer it with our own button. */
type InstallPrompt = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };
let deferred: InstallPrompt | null = null;
const listeners = new Set<() => void>();
if (isWeb && typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferred = e as InstallPrompt;
    listeners.forEach((l) => l());
  });
}

export function canPromptInstall(): boolean {
  return deferred !== null;
}

export function onInstallAvailable(cb: () => void): () => void {
  listeners.add(cb);
  return () => listeners.delete(cb);
}

export async function promptInstall(): Promise<boolean> {
  if (!deferred) return false;
  await deferred.prompt();
  const { outcome } = await deferred.userChoice;
  deferred = null;
  return outcome === 'accepted';
}
