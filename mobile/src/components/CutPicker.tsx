import { Pressable, StyleSheet, View } from 'react-native';

import { useT } from '@/lib/i18n';
import { S, makeStyles, useColors } from '@/lib/theme';
import type { Cut, FitPref } from '@/lib/types';
import { SegmentItem, tap, Txt } from './ui';

const CUTS: Cut[] = ['slim', 'regular', 'relaxed'];

/** Slim / Regular / Relaxed for tops and for bottoms. "No preference" (null) is where it starts; tap it to go back. */
export function CutPicker({ value, onChange }: { value: FitPref; onChange: (v: FitPref) => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  return (
    <View style={{ gap: S.lg }}>
      {(['top', 'bottom'] as const).map((part) => {
        const label = part === 'top' ? t.cutTop : t.cutBottom;
        const set = value[part] !== null;
        return (
          <View key={part}>
            <View style={styles.head}>
              <Txt v="title">{label}</Txt>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`${label}: ${t.cutAny}`}
                accessibilityState={{ selected: !set }}
                aria-pressed={!set}
                onPress={() => {
                  tap();
                  onChange({ ...value, [part]: null });
                }}
                style={styles.any}>
                <Txt v="smallSemi" color={set ? C.ink : C.muted} style={set ? styles.link : undefined}>
                  {t.cutAny}
                </Txt>
              </Pressable>
            </View>
            <View style={styles.seg} accessibilityRole="radiogroup" accessibilityLabel={label}>
              {CUTS.map((c) => (
                <SegmentItem
                  key={c}
                  role="radio"
                  on={value[part] === c}
                  label={t.cut[c]}
                  accessibilityLabel={`${label}: ${t.cut[c]}`}
                  onPress={() => onChange({ ...value, [part]: c })}
                />
              ))}
            </View>
          </View>
        );
      })}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 44 },
    any: { minHeight: 44, justifyContent: 'center', paddingLeft: S.md },
    link: { textDecorationLine: 'underline', textDecorationColor: C.rule },
    seg: { flexDirection: 'row', borderRadius: 999, padding: 4, gap: 4, backgroundColor: C.paper, borderWidth: 1, borderColor: C.rule },
  }),
);
