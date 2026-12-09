import * as Location from 'expo-location';

import { useStore } from './store';
import type { Condition, Weather } from './types';

let cache: { at: number; value: Weather } | null = null;

// WMO weather codes -> our coarse conditions
function toCondition(code: number, wind: number): Condition {
  if (code >= 95) return 'storm';
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return 'snow';
  if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82)) return 'rain';
  if (code === 45 || code === 48) return 'fog';
  if (wind >= 35) return 'wind';
  if (code >= 2) return 'cloudy';
  return 'clear';
}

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

/** Returns local weather or null (no permission / offline). Location never leaves the phone except to Open-Meteo. */
export async function getWeather(askPermission: boolean): Promise<Weather | null> {
  if (cache && Date.now() - cache.at < 30 * 60 * 1000) return cache.value;
  try {
    let { status } = await Location.getForegroundPermissionsAsync();
    if (status !== 'granted' && askPermission) {
      status = (await Location.requestForegroundPermissionsAsync()).status;
    }
    if (status !== 'granted') return null;
    const pos =
      (await Location.getLastKnownPositionAsync()) ??
      (await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Lowest }));
    // round to ~10 km for privacy
    const lat = pos.coords.latitude.toFixed(1);
    const lon = pos.coords.longitude.toFixed(1);
    const res = await fetch(
      `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,weather_code,wind_speed_10m`,
    );
    if (!res.ok) return null;
    const j = await res.json();
    const value: Weather = {
      temp_c: Math.round(j.current.temperature_2m),
      condition: toCondition(j.current.weather_code, j.current.wind_speed_10m ?? 0),
    };
    cache = { at: Date.now(), value };
    return value;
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
  return on ? getWeather(false) : null;
}

let forecastCache: { at: number; days: Record<string, Weather> } | null = null;

/**
 * Daily forecast for the next 8 days (YYYY-MM-DD -> average of the day's low and high, condition), for planned
 * days. Uses location only if it was already allowed; never asks. Empty when unavailable.
 */
export async function getForecast(): Promise<Record<string, Weather>> {
  if (forecastCache && Date.now() - forecastCache.at < 60 * 60 * 1000) return forecastCache.days;
  try {
    const { status } = await Location.getForegroundPermissionsAsync();
    if (status !== 'granted') return {};
    const pos =
      (await Location.getLastKnownPositionAsync()) ??
      (await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Lowest }));
    const lat = pos.coords.latitude.toFixed(1);
    const lon = pos.coords.longitude.toFixed(1);
    const res = await fetch(
      `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&daily=temperature_2m_max,temperature_2m_min,weather_code&forecast_days=8&timezone=auto`,
    );
    if (!res.ok) return {};
    const j = await res.json();
    const days: Record<string, Weather> = {};
    (j.daily?.time ?? []).forEach((d: string, i: number) => {
      days[d] = {
        temp_c: Math.round((j.daily.temperature_2m_max[i] + j.daily.temperature_2m_min[i]) / 2),
        condition: toCondition(j.daily.weather_code[i], 0),
      };
    });
    forecastCache = { at: Date.now(), days };
    return days;
  } catch {
    return {};
  }
}
