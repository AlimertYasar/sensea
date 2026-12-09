import Feather from '@expo/vector-icons/Feather';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { OCCASIONS, STYLE_PREVIEW, STYLES } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { makeStyles, R, S, useColors } from '@/lib/theme';
import type { Occasion, OutfitMode, Style } from '@/lib/types';
import { Garment } from './garments';
import { HangerIcon } from './HangerIcon';
import { tap, Txt } from './ui';

export const OCCASION_ICON: Record<Occasion, keyof typeof Feather.glyphMap> = {
  everyday: 'coffee',
  work: 'briefcase',
  date: 'heart',
  sport: 'activity',
  night_out: 'moon',
  travel: 'map',
};

const MODE_ICON: Record<OutfitMode, keyof typeof Feather.glyphMap | 'hanger'> = {
  drawing: 'edit-3',
  real: 'camera',
  wardrobe: 'hanger',
};

/** "ETKİNLİK" ··· "Günlük": a small section head with the current choice on the right. */
function Head({ label, value }: { label: string; value?: string }) {
  const C = useColors();
  const styles = useStyles();
  return (
    <View style={styles.head}>
      <Txt v="label" color={C.textDim} accessibilityRole="header">
        {label.toLocaleUpperCase()}
      </Txt>
      {value ? (
        <Txt v="small" color={C.textFaint} numberOfLines={1} style={{ flexShrink: 1 }}>
          {value}
        </Txt>
      ) : null}
    </View>
  );
}

/** Three-way switch for how the outfit is shown, with the chosen mode's one-line hint below. */
export function ModePicker({
  value,
  locks,
  onPick,
}: {
  value: OutfitMode;
  /** a short badge ("Premium Plus") for modes this account can't use yet */
  locks: Partial<Record<OutfitMode, string>>;
  onPick: (m: OutfitMode) => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  return (
    <View style={styles.section}>
      <Head label={t.modeLabel} />
      <View style={styles.seg} accessibilityRole="radiogroup">
        {(['drawing', 'real', 'wardrobe'] as OutfitMode[]).map((m) => {
          const on = m === value;
          const fg = on ? C.onBrand : locks[m] ? C.textDim : C.text;
          const icon = MODE_ICON[m];
          return (
            <Pressable
              key={m}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              accessibilityLabel={`${t.mode[m]}${locks[m] ? `, ${locks[m]}` : ''}`}
              onPress={() => {
                tap();
                onPick(m);
              }}
              style={({ pressed }) => [styles.segItem, on && styles.segOn, pressed && !on && { opacity: 0.7 }]}>
              {icon === 'hanger' ? <HangerIcon size={18} color={fg} /> : <Feather name={icon} size={18} color={fg} />}
              <Txt v="smallSemi" color={fg} numberOfLines={1}>
                {t.modeShort[m]}
              </Txt>
              {locks[m] && !on ? (
                <View style={styles.segLock}>
                  <Feather name={m === 'real' ? 'gift' : 'lock'} size={10} color={C.textDim} />
                </View>
              ) : null}
            </Pressable>
          );
        })}
      </View>
      <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }}>
        {t.modeHint[value]}
        {locks[value] ? ` · ${locks[value]}` : ''}
      </Txt>
    </View>
  );
}

/** Occasion as a row of icon tiles that scrolls sideways. */
export function OccasionPicker({ value, onPick }: { value: Occasion; onPick: (o: Occasion) => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  return (
    <View style={styles.section}>
      <Head label={t.occasionLabel} />
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={styles.rail}
        contentContainerStyle={styles.railIn}
        accessibilityRole="radiogroup">
        {OCCASIONS.map((o) => {
          const on = o === value;
          return (
            <Pressable
              key={o}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              onPress={() => {
                tap();
                onPick(o);
              }}
              style={({ pressed }) => [styles.tile, on && styles.tileOn, pressed && !on && { opacity: 0.7 }]}>
              <View style={[styles.tileIcon, on && { backgroundColor: 'transparent' }]}>
                <Feather name={OCCASION_ICON[o]} size={20} color={on ? C.onBrand : C.text} />
              </View>
              <Txt v="smallSemi" color={on ? C.onBrand : C.text} numberOfLines={1}>
                {t.occasion[o]}
              </Txt>
            </Pressable>
          );
        })}
      </ScrollView>
    </View>
  );
}

/** Style as small cards with a drawn preview; "My style" (the saved blend) comes first. */
export function TodayStylePicker({
  value,
  mine,
  onPick,
}: {
  /** null = my saved blend */
  value: Style | null;
  mine: Style[];
  onPick: (s: Style | null) => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const lead = mine[0] ?? 'casual';
  const blend = mine.length ? mine : [lead];
  // my blend: each piece of the preview comes from one of my styles in turn (top from the lead style)
  const mixed = {
    garments: [0, 1, 2].map((i) => STYLE_PREVIEW[blend[i % blend.length]].garments[i]),
    colors: [0, 1, 2].map((i) => STYLE_PREVIEW[blend[i % blend.length]].colors[i]),
  };
  const options: { key: Style | null; name: string; desc: string; preview: { garments: string[]; colors: string[] } }[] = [
    { key: null, name: t.myStyle, desc: blend.map((s) => t.style[s]).join(' + '), preview: mixed },
    ...STYLES.map((s) => ({ key: s, name: t.style[s], desc: t.styleDesc[s], preview: STYLE_PREVIEW[s] })),
  ];
  return (
    <View style={styles.section}>
      <Head label={t.styleLabel} />
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={styles.rail}
        contentContainerStyle={styles.railIn}
        accessibilityRole="radiogroup">
        {options.map((o) => {
          const on = o.key === value;
          const p = o.preview;
          return (
            <Pressable
              key={o.key ?? 'mine'}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              accessibilityLabel={`${o.name}. ${o.desc}`}
              onPress={() => {
                tap();
                onPick(o.key);
              }}
              style={({ pressed }) => [styles.card, on && styles.cardOn, pressed && !on && { opacity: 0.8 }]}>
              <View style={styles.preview}>
                {p.garments.map((g, i) => (
                  <View key={`${g}${i}`} style={{ marginLeft: i ? -10 : 0, transform: [{ rotate: `${(i - 1) * 6}deg` }] }}>
                    <Garment type={g} color={p.colors[i]} size={i === 2 ? 32 : 44} />
                  </View>
                ))}
                {o.key === null && (
                  <View style={styles.star}>
                    <Feather name="star" size={11} color={C.onBrand} />
                  </View>
                )}
              </View>
              <View style={styles.cardText}>
                <Txt v="smallSemi" numberOfLines={1}>
                  {o.name}
                </Txt>
                <Txt v="tiny" color={C.textDim} numberOfLines={2}>
                  {o.desc}
                </Txt>
              </View>
              {on && (
                <View style={styles.check}>
                  <Feather name="check" size={12} color={C.onBrand} />
                </View>
              )}
            </Pressable>
          );
        })}
      </ScrollView>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    section: { marginTop: S.xl },
    head: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between', gap: S.md, marginBottom: S.md },
    seg: {
      flexDirection: 'row',
      padding: 4,
      gap: 4,
      borderRadius: R.input,
      backgroundColor: C.surfaceHigh,
    },
    segItem: {
      flex: 1,
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 6,
      minHeight: 44,
      paddingHorizontal: 6,
      borderRadius: R.button - 2,
    },
    segOn: { backgroundColor: C.brand },
    segLock: { marginLeft: -2 },
    rail: { marginHorizontal: -S.gutter },
    railIn: { gap: 10, paddingHorizontal: S.gutter },
    tile: {
      minWidth: 84,
      paddingVertical: 12,
      paddingHorizontal: 12,
      alignItems: 'center',
      gap: 8,
      borderRadius: R.card,
      borderWidth: 1,
      borderColor: C.line,
      backgroundColor: C.surface,
    },
    tileOn: { backgroundColor: C.brand, borderColor: C.brand },
    tileIcon: {
      width: 40,
      height: 40,
      borderRadius: 20,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: C.bg,
    },
    card: {
      width: 140,
      borderRadius: R.card,
      borderWidth: 1,
      borderColor: C.line,
      backgroundColor: C.surface,
      overflow: 'hidden',
    },
    cardOn: { borderColor: C.brand, borderWidth: 2 },
    preview: {
      height: 80,
      flexDirection: 'row',
      alignItems: 'flex-end',
      justifyContent: 'center',
      paddingBottom: 6,
      backgroundColor: C.board,
    },
    star: {
      position: 'absolute',
      top: 8,
      left: 8,
      width: 20,
      height: 20,
      borderRadius: 10,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: C.brand,
    },
    cardText: { padding: 10, gap: 2 },
    check: {
      position: 'absolute',
      top: 8,
      right: 8,
      width: 22,
      height: 22,
      borderRadius: 11,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: C.brand,
    },
  }),
);
