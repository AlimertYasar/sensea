import { Feather } from '@expo/vector-icons';
import { Pressable, StyleSheet, View } from 'react-native';

import { R, S, makeStyles, useColors } from '@/lib/theme';
import { tap, Txt } from './ui';

/** The "no preference" choice beside a segment's title: a button like the others, filled and ticked while it is the answer. */
export function AnyPill({ on, label, title, onPress }: { on: boolean; label: string; title: string; onPress: () => void }) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${title}: ${label}`}
      accessibilityState={{ selected: on }}
      aria-pressed={on}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [styles.touch, pressed && { opacity: 0.7 }]}>
      <View style={[styles.pill, on && styles.on]}>
        {on ? <Feather name="check" size={14} color={C.segInk} /> : null}
        <Txt v="smallSemi" color={on ? C.segInk : C.ink} numberOfLines={1}>
          {label}
        </Txt>
      </View>
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    touch: { minHeight: 48, justifyContent: 'center', paddingLeft: S.md },
    pill: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 34, paddingHorizontal: 14, borderRadius: R.pill, borderWidth: 1, borderColor: C.outline },
    on: { backgroundColor: C.segOn, borderColor: C.segOn },
  }),
);
