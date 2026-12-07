import type React from 'react';

// Website build: no Sentry SDK (it would add ~2 MB to the page). Analytics are the same as in the apps.
export { track, type EventName } from './analytics';

export const sentryEnabled = false;
export const wrapRoot = <P extends Record<string, unknown>>(C: React.ComponentType<P>) => C;
export function reportError(_e: unknown) {}
