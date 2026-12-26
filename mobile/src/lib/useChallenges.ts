import { useEffect, useMemo } from 'react';

import { weeklyChallenges } from './challenges';
import { track } from './monitoring';
import { useStore } from './store';
import { useNow } from './useNow';

/** This week's challenges; finished ones are saved as badges (synced with the profile). */
export function useChallenges() {
  const entries = useStore((s) => s.entries);
  const wardrobe = useStore((s) => s.wardrobe);
  const tier = useStore((s) => s.tier);
  const badges = useStore((s) => s.profile.badges);
  const setProfile = useStore((s) => s.setProfile);
  const now = useNow();
  const week = useMemo(() => weeklyChallenges(entries, wardrobe, tier, now), [entries, wardrobe, tier, now]);

  useEffect(() => {
    const have = new Set(badges ?? []);
    const fresh = week.list.filter((c) => c.done && !have.has(`${week.id}:${c.key}`)).map((c) => `${week.id}:${c.key}`);
    if (fresh.length) {
      setProfile({ badges: [...(badges ?? []), ...fresh] });
      fresh.forEach(() => track('challenge_done'));
    }
  }, [week, badges, setProfile]);

  const all = badges ?? [];
  const weeks = new Map<string, number>();
  for (const b of all) weeks.set(b.split(':')[0], (weeks.get(b.split(':')[0]) ?? 0) + 1);
  const perfectWeeks = [...weeks.values()].filter((n) => n >= 3).length;
  return { ...week, done: week.list.filter((c) => c.done).length, total: all.length, perfectWeeks };
}
