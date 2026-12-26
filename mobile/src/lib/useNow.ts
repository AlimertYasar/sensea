import { useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { AppState } from 'react-native';

const STALE_MS = 60_000;

/**
 * The time, read again when the screen or the app is opened and when a new day begins. The main tabs stay open for
 * days, so a date taken once would keep showing yesterday's plan, weather and calendar.
 */
export function useNow(): Date {
  const [now, setNow] = useState(() => new Date());
  const look = useCallback(() => {
    setNow((was) => {
      const d = new Date();
      return d.getTime() - was.getTime() >= STALE_MS || d.toDateString() !== was.toDateString() ? d : was;
    });
  }, []);
  useFocusEffect(look);
  useEffect(() => {
    const sub = AppState.addEventListener('change', (s) => s === 'active' && look());
    return () => sub.remove();
  }, [look]);
  useEffect(() => {
    const midnight = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1).getTime();
    const timer = setTimeout(look, midnight - Date.now() + 1000);
    return () => clearTimeout(timer);
  }, [now, look]);
  return now;
}
