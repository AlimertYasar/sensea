import * as Location from 'expo-location';

import { weatherAt } from './api';
import { useStore } from './store';
import { within } from './timeout';
import type { Weather } from './types';

/** The outfit waits for the weather: indoors a phone may look for its place for minutes. */
const WAIT_MS = 8000;

/** Now and the next days (YYYY-MM-DD -> average of the day's low and high, condition), asked together. */
interface Sky {
  now: Weather;
  days: Record<string, Weather>;
}
let cache: { at: number; value: Sky } | null = null;
let asking: Promise<Sky> | null = null;

/** Ask for location once (if it can still be asked). True when weather can be used. */
export async function askLocation(): Promise<boolean> {
  try {
    const cur = await Location.getForegroundPermissionsAsync();
    if (cur.status === 'granted') return true;
    if (!cur.canAskAgain) return false;
    return (await Location.requestForegroundPermissionsAsync()).status === 'granted';
  } catch {
    return false;
  }
}

/** Rounded to ~10 km for privacy. The server asks Apple Weather and keeps no place (backend/app/weather.py). */
async function ask(): Promise<Sky> {
  const pos =
    (await within(Location.getLastKnownPositionAsync(), WAIT_MS).catch(() => null)) ??
    (await within(Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Lowest }), WAIT_MS));
  const near = (n: number) => Math.round(n * 10) / 10;
  const value = await within(weatherAt(near(pos.coords.latitude), near(pos.coords.longitude), Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'), WAIT_MS);
  cache = { at: Date.now(), value };
  return value;
}

/** Two screens asking at once share the answer. */
async function sky(maxAgeMs: number): Promise<Sky> {
  if (cache && Date.now() - cache.at < maxAgeMs) return cache.value;
  asking ??= ask().finally(() => (asking = null));
  return asking;
}

/**
 * "Use the weather" was turned on: is location allowed, and the weather if it could be read. Allowed without weather
 * (no signal right now) still turns it on.
 */
export async function startWeather(): Promise<{ allowed: boolean; weather: Weather | null }> {
  const allowed = await askLocation();
  return { allowed, weather: allowed ? await getWeather(false) : null };
}

/** Returns local weather or null (no permission / offline). */
export async function getWeather(askPermission: boolean): Promise<Weather | null> {
  try {
    let { status } = await Location.getForegroundPermissionsAsync();
    if (status !== 'granted' && askPermission) {
      status = (await Location.requestForegroundPermissionsAsync()).status;
    }
    return status === 'granted' ? (await sky(30 * 60 * 1000)).now : null;
  } catch {
    return null;
  }
}

/** Weather for an outfit request. Location is asked on the first outfit; a refusal never blocks the outfit. */
export async function outfitWeather(): Promise<Weather | null> {
  const { profile, setProfile } = useStore.getState();
  let on = profile.useWeather;
  if (on && !profile.locationAsked) {
    on = await askLocation();
    setProfile({ locationAsked: true, ...(on ? {} : { useWeather: false }) });
  }
  return on ? within(getWeather(false), 10_000).catch(() => null) : null;
}

/** The coming days, for planned days. Uses location only if it was already allowed; never asks. Empty when unavailable. */
export async function getForecast(): Promise<Record<string, Weather>> {
  try {
    const { status } = await Location.getForegroundPermissionsAsync();
    return status === 'granted' ? (await sky(60 * 60 * 1000)).days : {};
  } catch {
    return {};
  }
}
