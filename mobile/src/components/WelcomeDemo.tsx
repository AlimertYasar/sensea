import { StyleSheet, View } from 'react-native';
import Animated, { FadeInDown } from 'react-native-reanimated';

import { EMOTION_COLOR } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import { Garment } from './garments';
import { Txt } from './ui';

// A worked example on the welcome screen: what you write -> what Sensea reads -> colours -> outfit.
const MIX = [
  { key: 'excited' as const, pct: 58 },
  { key: 'tired' as const, pct: 34 },
];
const PALETTE = ['#E58A4E', '#E7B96A', '#D9CBB0', '#8C8579', '#2B2622'];
const PIECES = [
  { type: 'knit', color: '#E58A4E' },
  { type: 'jacket', color: '#D9CBB0' },
  { type: 'jeans', color: '#2B2622' },
  { type: 'sneakers', color: '#F2EEE8' },
];

export function WelcomeDemo({ compact }: { compact?: boolean }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const step = (i: number) => FadeInDown.delay(150 + i * 220).duration(450);
  const size = compact ? 48 : 60;

  return (
    <View style={styles.card} accessible accessibilityLabel={`${t.demoQuote} → ${t.emotion.excited}, ${t.emotion.tired}`}>
      <Animated.View entering={step(0)} style={styles.quote}>
        <Txt v="body" style={{ fontStyle: 'italic' }}>
          “{t.demoQuote}”
        </Txt>
      </Animated.View>

      <Animated.View entering={step(1)} style={styles.mix}>
        {MIX.map((m) => (
          <View key={m.key} style={styles.mixItem}>
            <View style={[styles.dot, { backgroundColor: EMOTION_COLOR[m.key] }]} />
            <Txt v="smallSemi">{t.emotion[m.key]}</Txt>
            <Txt v="small" color={C.textDim}>
              %{m.pct}
            </Txt>
          </View>
        ))}
      </Animated.View>

      <Animated.View entering={step(2)} style={styles.palette}>
        {PALETTE.map((hex) => (
          <View key={hex} style={[styles.chip, { backgroundColor: hex }]} />
        ))}
      </Animated.View>

      <Animated.View entering={step(3)} style={styles.pieces}>
        {PIECES.map((p) => (
          <View key={p.type} style={[styles.piece, { width: size + 12, height: size + 12 }]}>
            <Garment type={p.type} color={p.color} size={size} />
          </View>
        ))}
      </Animated.View>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { backgroundColor: C.surface, borderRadius: R.card, padding: S.lg, gap: S.md },
    quote: { borderLeftWidth: 3, borderLeftColor: C.brandSoft, paddingLeft: S.md },
    mix: { flexDirection: 'row', flexWrap: 'wrap', gap: S.md },
    mixItem: { flexDirection: 'row', alignItems: 'center', gap: 6 },
    dot: { width: 10, height: 10, borderRadius: 5 },
    palette: { flexDirection: 'row', height: 28, borderRadius: 8, overflow: 'hidden' },
    chip: { flex: 1 },
    pieces: { flexDirection: 'row', justifyContent: 'space-between' },
    piece: { borderRadius: 14, backgroundColor: C.board, alignItems: 'center', justifyContent: 'center' },
  }),
);
