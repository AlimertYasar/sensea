import { StyleSheet, View } from 'react-native';

import { EMOTION_COLOR, EMOTIONS } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import type { EmotionKey } from '@/lib/types';
import { Chip } from './ui';

export const MAX_FEELINGS = 3;

/** Feelings chosen by hand, for people who don't have their words read by AI. The first one leads the outfit. */
export function FeelingPicker({ value, onChange }: { value: EmotionKey[]; onChange: (v: EmotionKey[]) => void }) {
  const t = useT();
  const tap = (k: EmotionKey) => {
    if (value.includes(k)) onChange(value.filter((x) => x !== k));
    else if (value.length < MAX_FEELINGS) onChange([...value, k]);
  };
  return (
    <View style={styles.wrap} accessibilityLabel={t.pickFeelings}>
      {EMOTIONS.map((k) => (
        <Chip key={k} dot={EMOTION_COLOR[k]} label={t.emotion[k]} selected={value.includes(k)} onPress={() => tap(k)} testID={`feeling-${k}`} />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({ wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } });
