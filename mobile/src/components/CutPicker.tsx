import { StyleSheet, View } from 'react-native';

import { useT } from '@/lib/i18n';
import { S, makeStyles } from '@/lib/theme';
import type { Cut, FitPref } from '@/lib/types';
import { AnyPill } from './AnyPill';
import { SegmentItem, Txt } from './ui';

const CUTS: Cut[] = ['slim', 'regular', 'relaxed'];

/** Slim / Regular / Relaxed for tops and for bottoms. "No preference" (null) is where it starts; tap it to go back. */
export function CutPicker({ value, onChange }: { value: FitPref; onChange: (v: FitPref) => void }) {
  const styles = useStyles();
  const t = useT();
  return (
    <View style={{ gap: S.lg }}>
      {(['top', 'bottom'] as const).map((part) => {
        const label = part === 'top' ? t.cutTop : t.cutBottom;
        return (
          <View key={part}>
            <View style={styles.head}>
              <Txt v="title">{label}</Txt>
              <AnyPill on={value[part] === null} title={label} label={t.cutAny} onPress={() => onChange({ ...value, [part]: null })} />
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
    head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 48, marginBottom: 2 },
    seg: { flexDirection: 'row', borderRadius: 999, padding: 3, gap: 2, borderWidth: 1, borderColor: C.rule },
  }),
);
