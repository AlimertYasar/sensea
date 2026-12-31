import Feather from '@expo/vector-icons/Feather';
import type React from 'react';
import { useState } from 'react';
import { Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { OCCASIONS, stylesFor } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { SEASONS } from '@/lib/season';
import { useStore } from '@/lib/store';
import { makeStyles, R, S, useColors } from '@/lib/theme';
import type { Occasion, OutfitMode, Season, Style } from '@/lib/types';
import { StyleLook } from './Look';
import { SegmentItem, tap, Txt, SEG_SCALE, TILE_SCALE, useLargeText } from './ui';

export const OCCASION_ICON: Record<Occasion, keyof typeof Feather.glyphMap> = {
  everyday: 'coffee',
  work: 'briefcase',
  date: 'heart',
  sport: 'activity',
  night_out: 'moon',
  travel: 'map',
};


/** "Görünüm": Parçalar / Gardırop / Gerçekçi as a pill switch; the chosen one is a flat cap. Its hint sits below. */
export function ModePicker({
  value,
  locks,
  onPick,
  below,
}: {
  value: OutfitMode;
  /** shown instead of the mode's hint */
  below?: React.ReactNode;
  /** a short badge ("Premium Plus") for modes this account can't use yet */
  locks: Partial<Record<OutfitMode, string>>;
  onPick: (m: OutfitMode) => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  return (
    <View>
      <Txt v="label" color={C.muted} accessibilityRole="header" style={{ marginBottom: S.sm }}>
        {t.lookLabel}
      </Txt>
      <View style={styles.seg} accessibilityRole="radiogroup">
        {(['drawing', 'wardrobe', 'real'] as OutfitMode[]).map((m) => {
          const on = m === value;
          const fg = on ? C.segInk : C.muted;
          return (
            <SegmentItem
              key={m}
              role="radio"
              on={on}
              label={t.modeShort[m]}
              accessibilityLabel={`${t.mode[m]}${locks[m] ? `, ${locks[m]}` : ''}`}
              onPress={() => onPick(m)}
              style={[styles.segItem, large && styles.segTight]}>
              <Txt v="smallSemi" color={fg} numberOfLines={1} maxFontSizeMultiplier={TILE_SCALE}>
                {t.modeShort[m]}
              </Txt>
              {locks[m] && !on ? <Feather name={m === 'real' ? 'gift' : 'lock'} size={11} color={C.muted} /> : null}
            </SegmentItem>
          );
        })}
      </View>
      {below ?? (
        <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
          {t.modeHint[value]}
          {locks[value] ? ` · ${locks[value]}` : ''}
        </Txt>
      )}
    </View>
  );
}

/** A settings row: small label, big value, and a chevron (or an action word) on the right. */
export function OptionRow({
  label,
  value,
  onPress,
  action,
  icon,
  testID,
}: {
  label: string;
  value: string;
  onPress: () => void;
  /** a word instead of the chevron ("Aç") */
  action?: string;
  icon?: React.ReactNode;
  testID?: string;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      testID={testID}
      accessibilityRole="button"
      accessibilityLabel={`${label}: ${value}${action ? `. ${action}` : ''}`}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}>
      <View style={styles.rowText}>
        <Txt v="label" color={C.muted}>
          {label}
        </Txt>
        <View style={styles.rowValue}>
          {icon}
          <Txt v="title" numberOfLines={1} style={{ flexShrink: 1 }}>
            {value}
          </Txt>
        </View>
      </View>
      {action ? (
        <Txt v="smallSemi" style={styles.action}>
          {action}
        </Txt>
      ) : (
        <Feather name="chevron-right" size={22} color={C.muted} />
      )}
    </Pressable>
  );
}

/** Occasions as a grid of icon tiles (shown in a bottom sheet). */
export function OccasionPicker({ value, onPick }: { value: Occasion; onPick: (o: Occasion) => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  return (
    <View style={styles.grid} accessibilityRole="radiogroup">
      {OCCASIONS.map((o) => {
        const on = o === value;
        return (
          <Pressable
            key={o}
            accessibilityRole="radio"
            accessibilityState={{ checked: on }}
            aria-checked={on}
            onPress={() => {
              tap();
              onPick(o);
            }}
            style={({ pressed }) => [styles.tile, on && styles.tileOn, pressed && !on && { opacity: 0.7 }]}>
            <Feather name={OCCASION_ICON[o]} size={20} color={on ? C.accent : C.ink} />
            <Txt v="smallSemi" numberOfLines={large ? 2 : 1} maxFontSizeMultiplier={SEG_SCALE} style={large && { textAlign: 'center' }}>
              {t.occasion[o]}
            </Txt>
          </Pressable>
        );
      })}
    </View>
  );
}

export const SEASON_ICON: Record<Season, keyof typeof Feather.glyphMap> = {
  winter: 'cloud-snow',
  spring: 'sunrise',
  summer: 'sun',
  autumn: 'wind',
};

/** The four seasons as tiles (in a bottom sheet); the one that suits today says so. */
export function SeasonPicker({ value, auto, onPick }: { value: Season; auto: Season; onPick: (s: Season) => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  return (
    <View>
      <Txt v="small" color={C.muted} style={{ marginBottom: S.md }}>
        {t.seasonHint}
      </Txt>
      <View style={styles.grid} accessibilityRole="radiogroup">
        {SEASONS.map((s) => {
          const on = s === value;
          return (
            <Pressable
              key={s}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              aria-checked={on}
              accessibilityLabel={s === auto ? `${t.season[s]}, ${t.seasonToday}` : t.season[s]}
              onPress={() => {
                tap();
                onPick(s);
              }}
              style={({ pressed }) => [styles.tile, styles.seasonTile, on && styles.tileOn, pressed && !on && { opacity: 0.7 }]}>
              <Feather name={SEASON_ICON[s]} size={20} color={on ? C.accent : C.ink} />
              <Txt v="smallSemi">{t.season[s]}</Txt>
              {s === auto && (
                <Txt v="tiny" color={on ? C.ink2 : C.muted}>
                  {t.seasonToday}
                </Txt>
              )}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

/** The current style's name: "Benim stilim" for the saved blend. */
export function styleName(value: Style | null, t: ReturnType<typeof useT>) {
  return value === null ? t.myStyle : t.style[value];
}

const COLUMNS = 3;
const GAP = 10;
const BORDER = 2;
/** Width of each photo on the "My style" card: three of them leave the text less room. */
const minePhoto = (count: number) => (count > 2 ? 60 : 72);

/** Styles as photos of a model wearing them (shown in a bottom sheet). "My style" comes first, with a photo per style in the blend. */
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
  const fit = useStore((s) => s.profile.fit);
  const [width, setWidth] = useState(0);
  const size = Math.floor((Math.min(width, 520) - (COLUMNS - 1) * GAP) / COLUMNS) - 2 * BORDER;
  const blend: Style[] = mine.length ? mine : ['casual'];
  const mineNames = blend.map((s) => t.style[s]).join(' + ');

  const card = (key: Style | null, label: string, style: StyleProp<ViewStyle>, children: React.ReactNode) => {
    const on = key === value;
    return (
      <Pressable
        key={key ?? 'mine'}
        accessibilityRole="radio"
        accessibilityState={{ checked: on }}
        aria-checked={on}
        accessibilityLabel={label}
        onPress={() => {
          tap();
          onPick(key);
        }}
        style={({ pressed }) => [styles.card, style, on && styles.cardOn, pressed && !on && { opacity: 0.8 }]}>
        {children}
        {on && (
          <View style={styles.check}>
            <Feather name="check" size={13} color={C.accentInk} />
          </View>
        )}
      </Pressable>
    );
  };

  return (
    <View style={styles.styleGrid} accessibilityRole="radiogroup" onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
      {size > 0 && (
        <>
          {card(
            null,
            `${t.myStyle}. ${mineNames}`,
            styles.mine,
            <>
              {blend.map((s) => (
                <StyleLook key={s} value={s} fit={fit} size={minePhoto(blend.length)} />
              ))}
              <View style={styles.mineText}>
                <Txt v="title">{t.myStyle}</Txt>
                <Txt v="tiny" color={C.muted}>
                  {mineNames}
                </Txt>
              </View>
            </>,
          )}
          {stylesFor(fit).map((s) =>
            card(
              s,
              `${t.style[s]}. ${t.styleDesc[s]}`,
              { width: size + 2 * BORDER },
              <>
                <StyleLook value={s} fit={fit} size={size} />
                <Txt v="smallSemi" maxFontSizeMultiplier={TILE_SCALE} style={styles.styleName}>
                  {t.style[s]}
                </Txt>
              </>,
            ),
          )}
        </>
      )}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    seg: { flexDirection: 'row', padding: 3, gap: 2, borderRadius: R.pill, borderWidth: 1, borderColor: C.rule },
    segItem: { flexDirection: 'row', gap: 6, paddingHorizontal: 6 },
    segTight: { gap: 3, paddingHorizontal: 2 },
    row: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      minHeight: 60,
      paddingVertical: S.sm,
      borderTopWidth: 1,
      borderTopColor: C.rule,
    },
    rowText: { flex: 1, minWidth: 0, gap: 2 },
    rowValue: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    action: { textDecorationLine: 'underline', textDecorationColor: C.rule, minHeight: 44, lineHeight: 44, paddingHorizontal: 4 },
    grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, paddingBottom: S.md },
    tile: {
      flexBasis: '30%',
      flexGrow: 1,
      minHeight: 84,
      paddingVertical: 14,
      paddingHorizontal: 10,
      alignItems: 'center',
      justifyContent: 'center',
      gap: 8,
      borderRadius: R.card,
      borderWidth: 1,
      borderColor: C.rule,
      backgroundColor: C.paper2,
    },
    seasonTile: { flexBasis: '46%', minHeight: 104 },
    tileOn: { backgroundColor: C.accentSoft, borderColor: C.accent },
    styleGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: GAP, paddingBottom: S.md },
    card: { borderRadius: R.card, borderWidth: BORDER, borderColor: C.rule, backgroundColor: C.paper2, overflow: 'hidden' },
    cardOn: { borderColor: C.accent, backgroundColor: C.accentSoft },
    mine: { width: '100%', maxWidth: 520, flexDirection: 'row', alignItems: 'center' },
    mineText: { flex: 1, minWidth: 0, gap: 2, paddingVertical: 8, paddingLeft: 12, paddingRight: 36 },
    styleName: { textAlign: 'center', paddingHorizontal: 4, paddingVertical: 10 },
    check: {
      position: 'absolute',
      top: 8,
      right: 8,
      width: 24,
      height: 24,
      borderRadius: 12,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: C.accent,
    },
  }),
);
