import Feather from '@expo/vector-icons/Feather';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';

import { Garment } from '@/components/garments';
import { Screen, tap, TopBar, Txt, TILE_SCALE } from '@/components/ui';
import { BASIC_SLOTS } from '@/lib/catalog';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { FAMILIES, FAMILY_SWATCH } from '@/lib/prefs';
import { useStore } from '@/lib/store';
import { womensOnly } from '@/lib/styleQuiz';
import { F, R, S, makeStyles, readableOn, rimOf, useColors } from '@/lib/theme';
import type { Slot } from '@/lib/types';

const SLOT_ORDER: Slot[] = ['top', 'outer', 'bottom', 'one_piece', 'shoes', 'accessory'];

/** "Never suggest these": colours and pieces that never appear in an outfit. */
export default function AvoidSettings() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const { width } = useWindowDimensions();
  const profile = useStore((s) => s.profile);
  const setProfile = useStore((s) => s.setProfile);
  const cols = Math.min(width, 640) < 380 ? 3 : 4;
  const tileW = `${100 / cols}%` as const;

  const toggle = (key: 'avoidColors' | 'avoidTypes', v: string) => {
    tap();
    const cur = profile[key];
    setProfile({ [key]: cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v] });
    track('prefs_changed');
  };

  // women's pieces are never suggested in the men's section, so there is nothing to rule out; one ruled out before can be undone
  const listed = (g: string) => profile.fit !== 'menswear' || !womensOnly(g) || profile.avoidTypes.includes(g);
  const bySlot = SLOT_ORDER.map((slot) => ({
    slot,
    types: Object.keys(BASIC_SLOTS).filter((g) => BASIC_SLOTS[g] === slot && listed(g)),
  })).filter((g) => g.types.length);
  const n = profile.avoidColors.length + profile.avoidTypes.length;

  return (
    <Screen>
      <TopBar
        right={
          n > 0 ? (
            <Pressable
              accessibilityRole="button"
              onPress={() => setProfile({ avoidColors: [], avoidTypes: [] })}
              hitSlop={8}>
              <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
                {t.avoidClear}
              </Txt>
            </Pressable>
          ) : undefined
        }
      />
      <Txt v="h1" accessibilityRole="header">
        {t.avoidScreenTitle}
      </Txt>
      <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }}>
        {t.avoidScreenHint}
      </Txt>
      <Txt v="smallSemi" style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
        {n ? fmt(t.avoidCount, { c: profile.avoidColors.length, p: profile.avoidTypes.length }) : t.avoidNone}
      </Txt>

      <View style={styles.block}>
        <Txt v="h3">{t.avoidColors}</Txt>
        <View style={styles.grid}>
          {FAMILIES.map((f) => {
            const on = profile.avoidColors.includes(f);
            return (
              <Pressable
                key={f}
                accessibilityRole="checkbox"
                accessibilityState={{ checked: on }}
                aria-checked={on}
                accessibilityLabel={t.colorNames[f]}
                onPress={() => toggle('avoidColors', f)}
                style={[styles.colorTile, { width: tileW }]}>
                <View style={[styles.swatch, { backgroundColor: FAMILY_SWATCH[f] }, rimOf(C, FAMILY_SWATCH[f]), on && styles.swatchOn]}>
                  {on && <Feather name="slash" size={20} color={readableOn(FAMILY_SWATCH[f])} />}
                </View>
                <Txt v="tiny" color={on ? C.text : C.textDim} style={on ? styles.strike : undefined} numberOfLines={1} maxFontSizeMultiplier={TILE_SCALE}>
                  {t.colorNames[f]}
                </Txt>
              </Pressable>
            );
          })}
        </View>
      </View>

      <View style={styles.block}>
        <Txt v="h3">{t.avoidTypes}</Txt>
        {bySlot.map(({ slot, types }) => (
          <View key={slot} style={{ marginTop: S.lg }}>
            <Txt v="smallSemi" color={C.textDim} style={{ marginBottom: S.sm }}>
              {t.slot[slot]}
            </Txt>
            <View style={styles.grid}>
              {types.map((g) => {
                const on = profile.avoidTypes.includes(g);
                return (
                  <View key={g} style={{ width: tileW, padding: 4 }}>
                    <Pressable
                      accessibilityRole="checkbox"
                      accessibilityState={{ checked: on }}
                      aria-checked={on}
                      accessibilityLabel={t.garment[g]}
                      onPress={() => toggle('avoidTypes', g)}
                      style={({ pressed }) => [styles.piece, on && styles.pieceOn, pressed && { opacity: 0.7 }]}>
                      <View style={{ opacity: on ? 0.3 : 1 }}>
                        <Garment type={g} color={C.scheme === 'light' ? '#CDBFA8' : '#8E8A83'} size={44} />
                      </View>
                      <Txt v="tiny" numberOfLines={2} maxFontSizeMultiplier={1.1} color={on ? C.textDim : C.text} style={[styles.pieceName, on && styles.strike]}>
                        {t.garment[g]}
                      </Txt>
                      {on && (
                        <View style={styles.badge}>
                          <Feather name="slash" size={11} color={C.onBrand} />
                        </View>
                      )}
                    </Pressable>
                  </View>
                );
              })}
            </View>
          </View>
        ))}
      </View>
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    block: { marginTop: S.xl, paddingTop: S.xl, borderTopWidth: 1, borderTopColor: C.line },
    grid: { flexDirection: 'row', flexWrap: 'wrap', marginHorizontal: -4 },
    colorTile: { alignItems: 'center', gap: 6, paddingVertical: S.sm },
    swatch: {
      width: 48,
      height: 48,
      borderRadius: 24,
      alignItems: 'center',
      justifyContent: 'center',
    },
    swatchOn: { borderWidth: 2, borderColor: C.text },
    strike: { textDecorationLine: 'line-through', fontFamily: F.bodyMed },
    pieceName: { textAlign: 'center' },
    piece: {
      flexGrow: 1, // a two-line name makes the whole row that tall
      alignItems: 'center',
      gap: 4,
      paddingVertical: S.md,
      paddingHorizontal: 4,
      borderRadius: R.input,
      borderWidth: 1,
      borderColor: C.line,
      backgroundColor: C.surface,
    },
    pieceOn: { borderColor: C.text, backgroundColor: C.surfaceHigh },
    badge: {
      position: 'absolute',
      top: 6,
      right: 6,
      width: 20,
      height: 20,
      borderRadius: 10,
      backgroundColor: C.brand,
      alignItems: 'center',
      justifyContent: 'center',
    },
  }),
);
