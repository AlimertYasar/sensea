import { StyleSheet, View } from 'react-native';

import { SEG_SCALE, SegmentItem, Txt, useLargeText } from '@/components/ui';
import { fmt, useT } from '@/lib/i18n';
import type { Period } from '@/lib/plans';
import { R, S, makeStyles, useColors } from '@/lib/theme';

/** Monthly or yearly. `percent`: what the year saves on the chosen plan, null when it saves nothing. */
export function PeriodPicker({ value, onChange, percent }: { value: Period; onChange: (p: Period) => void; percent: number | null }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  return (
    <View style={styles.row} accessibilityRole="radiogroup" accessibilityLabel={t.periodLabel}>
      {(['month', 'year'] as const).map((p) => {
        const on = p === value;
        const tag = p === 'year' && percent ? fmt(t.yearTag, { n: percent }) : null;
        return (
          <SegmentItem
            key={p}
            role="radio"
            on={on}
            label={t.period[p]}
            accessibilityLabel={[t.period[p], tag].filter(Boolean).join(', ')}
            onPress={() => onChange(p)}
            testID={`period-${p}`}
            style={[styles.item, large && styles.stacked]}>
            <Txt v="smallSemi" color={on ? C.segInk : C.muted} maxFontSizeMultiplier={SEG_SCALE}>
              {t.period[p]}
            </Txt>
            {!!tag && (
              <View style={styles.tag}>
                <Txt v="tiny" color={C.accentInk} numberOfLines={1} maxFontSizeMultiplier={SEG_SCALE}>
                  {tag}
                </Txt>
              </View>
            )}
          </SegmentItem>
        );
      })}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    row: { flexDirection: 'row', borderRadius: R.card, padding: 3, gap: 2, borderWidth: 1, borderColor: C.rule, marginTop: S.xl },
    item: { flexDirection: 'row', gap: 8, minHeight: 44, borderRadius: R.card - 3 },
    stacked: { flexDirection: 'column', gap: 4, paddingVertical: 8 },
    tag: { borderRadius: R.pill, paddingHorizontal: 8, paddingVertical: 2, backgroundColor: C.accent },
  }),
);
