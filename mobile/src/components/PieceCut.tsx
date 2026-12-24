import { StyleSheet, View } from 'react-native';

import { GARMENT_SLOTS } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { S, makeStyles, useColors } from '@/lib/theme';
import type { Cut } from '@/lib/types';
import { SegmentItem, Txt } from './ui';

const CUTS: Cut[] = ['slim', 'regular', 'relaxed'];

/** The cut of one wardrobe piece (Baggy for trousers, Oversize for tops). Optional: tapping the chosen one clears it. */
export function PieceCut({ type, value, onChange, hint }: { type: string; value: Cut | null; onChange: (c: Cut | null) => void; hint?: string }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const names = GARMENT_SLOTS[type] === 'bottom' ? t.pieceCutBottom : t.pieceCutTop;
  return (
    <View style={{ gap: S.sm }} testID="piece-cut">
      <Txt v="smallSemi" color={C.textDim}>
        {t.pieceCut}
      </Txt>
      <View style={styles.seg} accessibilityRole="radiogroup" accessibilityLabel={t.pieceCut}>
        {CUTS.map((c) => (
          <SegmentItem key={c} role="radio" on={value === c} label={names[c]} onPress={() => onChange(value === c ? null : c)} />
        ))}
      </View>
      {hint && (
        <Txt v="small" color={C.muted}>
          {hint}
        </Txt>
      )}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    seg: { flexDirection: 'row', borderRadius: 999, padding: 3, gap: 2, borderWidth: 1, borderColor: C.rule },
  }),
);
