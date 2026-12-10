import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { Pressable, StyleSheet, View } from 'react-native';

import { useLocale, useT } from '@/lib/i18n';
import { fromWardrobe, isSaved, type OutfitRef } from '@/lib/journal';
import { HEART, R, S, makeStyles, useColors } from '@/lib/theme';
import type { Outfit } from '@/lib/types';
import { Garment } from './garments';
import { HangerIcon } from './HangerIcon';
import { MoodSwatch } from './MoodSwatch';
import { Check } from './Selection';
import { Txt } from './ui';

const ORDER = ['outer', 'top', 'one_piece', 'bottom', 'shoes', 'accessory'];

/** The outfit's pieces laid out small: up to four, two by two. */
export function MiniBoard({ outfit, size }: { outfit: Outfit; size: number }) {
  const items = [...outfit.items].sort((a, b) => ORDER.indexOf(a.slot) - ORDER.indexOf(b.slot)).slice(0, 4);
  const g = Math.floor(size * 0.4);
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', alignContent: 'center', flex: 1, padding: 6 }}>
      {items.map((it, i) => (
        <View key={i} style={{ width: g + 4, height: g + 4, alignItems: 'center', justifyContent: 'center' }}>
          <Garment type={it.type} color={it.color_hex} size={g} />
        </View>
      ))}
    </View>
  );
}

/** Short date: "9 Ara" / "9 Dec". */
export function shortDate(ts: number, locale: string) {
  return new Date(ts).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { day: 'numeric', month: 'short' });
}

/**
 * One outfit as a card: the model photo when there is one, otherwise the drawn pieces; the feeling's colours on
 * top, the pieces' colours as a strip at the bottom, its name and a short date under it.
 */
export function OutfitCard({
  item,
  width,
  onPress,
  onLongPress,
  selecting,
  picked,
  compact,
}: {
  item: OutfitRef;
  width: number;
  onPress: () => void;
  onLongPress?: () => void;
  selecting?: boolean;
  picked?: boolean;
  /** smaller text and no badges (the Today strip) */
  compact?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { entry, index } = item;
  const o = entry.rec.outfits[index];
  if (!o) return null;
  const photo = entry.renders?.[index];
  const saved = isSaved(entry, index);
  const own = fromWardrobe(item);
  return (
    <Pressable
      onPress={onPress}
      onLongPress={onLongPress}
      accessibilityRole="button"
      accessibilityState={selecting ? { checked: !!picked } : undefined}
      accessibilityLabel={`${o.title}, ${t.emotion[entry.rec.dominant]}, ${shortDate(entry.createdAt, locale)}`}
      style={({ pressed }) => [{ width }, pressed && { opacity: 0.8 }]}>
      <View style={[styles.board, { height: Math.round(width * 1.1) }, picked && styles.boardOn]}>
        {photo ? (
          <Image source={{ uri: photo }} style={StyleSheet.absoluteFill} contentFit="cover" contentPosition="top" />
        ) : (
          <MiniBoard outfit={o} size={width} />
        )}
        <MoodSwatch emotions={entry.rec.emotions} height={6} radius={0} style={styles.mood} />
        <View style={styles.strip}>
          {o.items.map((it, i) => (
            <View key={i} style={{ flex: 1, backgroundColor: it.color_hex }} />
          ))}
        </View>
        {!compact && (own || (saved && !selecting)) ? (
          <View style={styles.badges}>
            {own && (
              <View style={styles.badge}>
                <HangerIcon size={13} color={C.text} />
              </View>
            )}
            {saved && !selecting && (
              <View style={styles.badge}>
                <Feather name="heart" size={12} color={HEART} />
              </View>
            )}
          </View>
        ) : null}
        {selecting && (
          <View style={styles.check}>
            <Check on={!!picked} />
          </View>
        )}
      </View>
      <Txt v={compact ? 'tiny' : 'smallSemi'} numberOfLines={1} style={{ marginTop: S.sm }}>
        {o.title}
      </Txt>
      <Txt v="tiny" color={C.textDim} numberOfLines={1}>
        {compact ? shortDate(entry.createdAt, locale) : `${t.emotion[entry.rec.dominant]} · ${shortDate(entry.createdAt, locale)}`}
      </Txt>
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    board: { borderRadius: R.card, backgroundColor: C.board, overflow: 'hidden', borderWidth: 2, borderColor: 'transparent' },
    boardOn: { borderColor: C.text },
    mood: { position: 'absolute', left: 0, right: 0, top: 0 },
    strip: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 6, flexDirection: 'row' },
    badges: { position: 'absolute', top: 12, left: 8, flexDirection: 'row', gap: 4 },
    badge: {
      width: 24,
      height: 24,
      borderRadius: 12,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: C.surface,
    },
    check: { position: 'absolute', top: 12, right: 10 },
  }),
);
