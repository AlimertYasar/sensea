import { useMemo } from 'react';
import type { StyleProp, ViewStyle } from 'react-native';

import { EMOTION_COLOR } from '@/lib/catalog';
import { buildIntroRibbons, buildRibbons, CALM_MOODS, glowColor, normalizeMoods, type Mood, type MoodColor, type Ribbon } from '@/lib/moodLight';
import type { EmotionKey } from '@/lib/types';

export type MoodLightProps = {
  /** the feelings in the mix; empty = calm, neutral light */
  moods?: Mood[];
  /** optional explicit hex colours and shares (bypasses EMOTION_COLOR / glowColor lifting) */
  colors?: MoodColor[];
  /** ready-made ribbons instead of ones built from `moods` and `seed` (keep the array the same between renders) */
  ribbons?: Ribbon[];
  /** only the ribbons of this `group` stay bright, the others fade back; the light itself goes on as it was */
  pick?: string | null;
  /** draw ribbons with the 4-stroke additive stack (wide haze, narrow haze, glow, core line) and intro ribbon formula */
  fourLayer?: boolean;
  /** omit the night sky gradient behind the ribbons (when crossfading lights over a shared night layer) */
  transparent?: boolean;
  /** omit the film grain overlay */
  noGrain?: boolean;
  /** same seed, same light (seedOf(entry.id)) */
  seed?: number;
  /** where the ribbons sit, as a fraction of the height (above 1 shows only their tops) */
  horizon?: number;
  height: number;
  /** melt the bottom of the night into this colour (the page), as on Today and Result */
  fadeTo?: string;
  /** with `fadeTo`: the night stays fully dark down to this fraction of the height, so text above it keeps its contrast */
  solid?: number;
  /** false: one still frame (small cards) */
  animate?: boolean;
  /** hold the current frame for a moment (while a page is swiped over the light), then carry on from it */
  paused?: boolean;
  radius?: number;
  style?: StyleProp<ViewStyle>;
};

/** The colours each feeling glows in on the night (dark feelings lifted so they show). */
export function moodColors(moods: Mood[]) {
  const list = normalizeMoods(moods.length ? moods : CALM_MOODS);
  return list.map((m) => ({ color: glowColor(EMOTION_COLOR[m.key as EmotionKey] ?? EMOTION_COLOR.calm), share: m.share }));
}

const NO_MOODS: Mood[] = [];

export function useRibbons({ ribbons, moods = NO_MOODS, colors, fourLayer, seed = 1, horizon = 0.62 }: MoodLightProps): Ribbon[] {
  return useMemo(() => {
    if (ribbons) return ribbons;
    const palette = colors ?? moodColors(moods);
    return fourLayer ? buildIntroRibbons(palette, seed, horizon) : buildRibbons(palette, seed, horizon);
  }, [ribbons, colors, moods, fourLayer, seed, horizon]);
}
