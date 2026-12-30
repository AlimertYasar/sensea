import Feather from '@expo/vector-icons/Feather';
import { Pressable, StyleSheet, View } from 'react-native';

import { R, S, makeStyles, useColors } from '@/lib/theme';
import { tap, Txt } from './ui';

/** One answer out of a few, as large rows (the welcome steps); more than three rows are lower, so they fit a phone. */
export function ChoiceList<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { key: T; label: string }[];
  value: T | null;
  onChange: (v: T) => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const many = options.length > 3;
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={label} style={{ gap: many ? 10 : 12 }}>
      {options.map((o) => {
        const on = o.key === value;
        return (
          <Pressable
            key={o.key}
            accessibilityRole="radio"
            accessibilityState={{ checked: on }}
            aria-checked={on}
            onPress={() => {
              tap();
              onChange(o.key);
            }}
            style={({ pressed }) => [styles.option, many && styles.low, on && styles.optionOn, pressed && !on && { opacity: 0.8 }]}>
            <Txt v={many ? 'h3' : 'h2'} style={{ flex: 1 }}>
              {o.label}
            </Txt>
            <View style={[styles.check, on && styles.checkOn]}>{on && <Feather name="check" size={16} color={C.accentInk} />}</View>
          </Pressable>
        );
      })}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    option: {
      flexDirection: 'row',
      alignItems: 'center',
      minHeight: 84,
      paddingHorizontal: S.lg,
      borderRadius: R.panel,
      borderWidth: 2,
      borderColor: C.rule,
      backgroundColor: C.paper2,
    },
    low: { minHeight: 64 },
    optionOn: { borderColor: C.accent, backgroundColor: C.accentSoft },
    check: { width: 28, height: 28, borderRadius: 14, borderWidth: 1, borderColor: C.muted, alignItems: 'center', justifyContent: 'center' },
    checkOn: { backgroundColor: C.accent, borderColor: C.accent },
  }),
);
