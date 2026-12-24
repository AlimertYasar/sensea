import type { StyleProp, ViewStyle } from 'react-native';

import { EMOTION_COLOR } from '@/lib/catalog';
import { CALM_MOODS, glowColor, normalizeMoods, type Mood } from '@/lib/moodLight';
import type { EmotionKey } from '@/lib/types';

export type MoodLightProps = {
  /** the feelings in the mix; empty = calm, neutral light */
  moods: Mood[];
  /** same seed, same light (seedOf(entry.id)) */
  seed: number;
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
