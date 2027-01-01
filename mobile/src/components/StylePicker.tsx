import Feather from '@expo/vector-icons/Feather';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { stylesFor } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { makeStyles, R, useColors } from '@/lib/theme';
import type { Style } from '@/lib/types';
import { StyleLook } from './Look';
import { tap, Txt, TILE_SCALE } from './ui';

export const MAX_STYLES = 3;
const COLUMNS = 3;
const GAP = 10;
const BORDER = 2;

/** Pick 1–3 styles. The first one picked leads the blend. */
export function StylePicker({ value, onChange }: { value: Style[]; onChange: (s: Style[]) => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const fit = useStore((s) => s.profile.fit);
  const [width, setWidth] = useState(0);
  const size = Math.floor((Math.min(width, 520) - (COLUMNS - 1) * GAP) / COLUMNS) - 2 * BORDER;

  const toggle = (s: Style) => {
    tap();
    if (value.includes(s)) {
      onChange(value.length > 1 ? value.filter((x) => x !== s) : value); // the only one stays, and counts as chosen
    } else if (value.length < MAX_STYLES) {
      onChange([...value, s]);
    } else {
      onChange([...value.slice(1), s]); // full: drop the oldest pick
    }
  };

  return (
    <View style={styles.grid} onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
      {size > 0 && stylesFor(fit).map((s) => {
        const order = value.indexOf(s);
        const on = order >= 0;
        return (
          <Pressable
            key={s}
            accessibilityRole="checkbox"
            accessibilityState={{ checked: on }}
            aria-checked={on}
            accessibilityLabel={`${t.style[s]}. ${order === 0 && value.length > 1 ? t.styleLead : t.styleDesc[s]}`}
            onPress={() => toggle(s)}
            style={({ pressed }) => [styles.card, { width: size + 2 * BORDER }, on && styles.cardOn, pressed && { opacity: 0.85 }]}>
            <StyleLook value={s} fit={fit} size={size} style={styles.look} />
            {on && (
              <View style={styles.check}>
                {order === 0 ? <Feather name="star" size={12} color={C.onBrand} /> : <Feather name="check" size={13} color={C.onBrand} />}
              </View>
            )}
            <Txt v="smallSemi" maxFontSizeMultiplier={TILE_SCALE} style={styles.name}>
              {t.style[s]}
            </Txt>
          </Pressable>
        );
      })}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    grid: { flexDirection: 'row', flexWrap: 'wrap', gap: GAP },
    card: { borderRadius: R.card, backgroundColor: C.surface, borderWidth: BORDER, borderColor: C.surface, overflow: 'hidden' },
    cardOn: { borderColor: C.accent },
    look: { borderRadius: 0 },
    name: { textAlign: 'center', paddingHorizontal: 4, paddingVertical: 10 },
    check: {
      position: 'absolute',
      top: 8,
      right: 8,
      width: 22,
      height: 22,
      borderRadius: 11,
      backgroundColor: C.brand,
      alignItems: 'center',
      justifyContent: 'center',
    },
  }),
);
