import type { Season, Weather } from './types';

export const SEASONS: Season[] = ['winter', 'spring', 'summer', 'autumn'];

/**
 * The season chosen by itself: by today's temperature when it is known, else by the calendar. Between cold and hot the
 * first half of the year is spring and the second half autumn, so a mild December day never says winter.
 */
export function autoSeason(weather: Weather | null, now: Date): Season {
  const m = now.getMonth(); // 0 = January
  if (!weather) return (['winter', 'spring', 'summer', 'autumn'] as const)[Math.floor(((m + 1) % 12) / 3)];
  const coldMonths = m <= 2 || m >= 10;
  const summerMonths = m >= 5 && m <= 7;
  if (weather.condition === 'snow' || weather.temp_c <= (coldMonths ? 12 : 8)) return 'winter';
  if (weather.temp_c >= (summerMonths ? 20 : 24)) return 'summer';
  return m < 6 ? 'spring' : 'autumn';
}

/** What an outfit request says about the day: a picked season, else the real weather, else the calendar's season. */
export function dayFor(picked: Season | null | undefined, weather: Weather | null, now: Date): { weather?: Weather; season?: Season } {
  if (picked) return { season: picked };
  return weather ? { weather } : { season: autoSeason(null, now) };
}
