import Feather from '@expo/vector-icons/Feather';
import { Pressable, StyleSheet, View } from 'react-native';

import { R, S, makeStyles, useColors } from '@/lib/theme';
import { tap, Txt } from './ui';

/** One answer out of a few, one row each (the welcome steps). */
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
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={label} style={{ gap: 10 }}>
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
            style={({ pressed }) => [styles.option, on && styles.optionOn, pressed && !on && { opacity: 0.8 }]}>
            <Txt v="title" style={{ flex: 1 }}>
              {o.label}
            </Txt>
            <View style={[styles.check, on && styles.checkOn]}>{on && <Feather name="check" size={14} color={C.accentInk} />}</View>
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
      minHeight: 56,
      paddingHorizontal: S.md,
      borderRadius: R.input,
      borderWidth: 1,
      borderColor: C.rule,
      backgroundColor: C.paper2,
    },
    optionOn: { borderColor: C.accent, backgroundColor: C.accentSoft },
    check: { width: 22, height: 22, borderRadius: 11, borderWidth: 1, borderColor: C.muted, alignItems: 'center', justifyContent: 'center' },
    checkOn: { backgroundColor: C.accent, borderColor: C.accent },
  }),
);
