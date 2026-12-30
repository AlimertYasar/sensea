import { Pressable, StyleSheet, View } from 'react-native';

import { useT } from '@/lib/i18n';
import { S, makeStyles, useColors } from '@/lib/theme';
import type { Coverage } from '@/lib/types';
import { SegmentItem, tap, Txt } from './ui';

const LEVELS: Coverage[] = ['covered', 'balanced', 'bold'];

/** How much outfits show (women's section). "Follow my mood" (null) is where it starts; tap it to go back.
 * A teenager (`young`) is not offered "bold"; the server treats it as balanced too (schemas.Covered). */
export function CoveragePicker({ value: chosen, onChange, young }: { value: Coverage | null; onChange: (v: Coverage | null) => void; young: boolean }) {
  const value = young && chosen === 'bold' ? 'balanced' : chosen;
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const set = value !== null;
  return (
    <View>
      <View style={styles.head}>
        <Txt v="title" style={{ flexShrink: 1 }}>
          {t.coverageTitle}
        </Txt>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`${t.coverageTitle}: ${t.coverageAny}`}
          accessibilityState={{ selected: !set }}
          aria-pressed={!set}
          onPress={() => {
            tap();
            onChange(null);
          }}
          style={styles.any}>
          <Txt v="smallSemi" color={set ? C.ink : C.muted} style={set ? styles.link : undefined}>
            {t.coverageAny}
          </Txt>
        </Pressable>
      </View>
      <View style={styles.seg} accessibilityRole="radiogroup" accessibilityLabel={t.coverageTitle}>
        {LEVELS.filter((l) => !young || l !== 'bold').map((l) => (
          <SegmentItem
            key={l}
            role="radio"
            on={value === l}
            label={t.coverage[l]}
            accessibilityLabel={`${t.coverageTitle}: ${t.coverage[l]}`}
            onPress={() => onChange(l)}
          />
        ))}
      </View>
      <Txt v="small" color={C.textDim} style={styles.about}>
        {t.coverageAbout[value ?? 'any']}
      </Txt>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 44 },
    any: { minHeight: 44, justifyContent: 'center', paddingLeft: S.md },
    link: { textDecorationLine: 'underline', textDecorationColor: C.rule },
    seg: { flexDirection: 'row', borderRadius: 999, padding: 3, gap: 2, borderWidth: 1, borderColor: C.rule },
    about: { marginTop: S.sm, minHeight: 40 }, // two lines, so the page doesn't jump between choices
  }),
);
