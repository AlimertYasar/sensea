import * as Sentry from '@sentry/react-native';

// Crash reporting (Sentry) + anonymous product analytics (our own backend counters).
// Both are privacy-first: no user text, photos or identifiers are ever attached.

const DSN = process.env.EXPO_PUBLIC_SENTRY_DSN;
export const sentryEnabled = !!DSN;

if (DSN) {
  Sentry.init({
    dsn: DSN,
    sendDefaultPii: false,
    tracesSampleRate: 0,
    beforeBreadcrumb: (b) => (b.category === 'console' || b.category === 'xhr' || b.category === 'fetch' ? null : b),
    beforeSend: (event) => {
      delete event.request; // never ship request bodies (could contain the user's text)
      delete event.user;
      return event;
    },
  });
}

export const wrapRoot = <P extends Record<string, unknown>>(C: React.ComponentType<P>) => (DSN ? Sentry.wrap(C) : C);

export function reportError(e: unknown) {
  if (DSN) Sentry.captureException(e);
}

export { track, type EventName } from './analytics';
