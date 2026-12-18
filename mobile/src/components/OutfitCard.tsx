import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { useMemo } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { useLocale, useT } from '@/lib/i18n';
import { fromWardrobe, isSaved, type OutfitRef } from '@/lib/journal';
import { moodsOf, seedOf } from '@/lib/moodLight';
import { HEART, R, lit, makeStyles, useColors } from '@/lib/theme';
import type { Outfit } from '@/lib/types';
import { Garment } from './garments';
import { HangerIcon } from './HangerIcon';
import { MoodLight } from './MoodLight';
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
 * One outfit as a card: a small strip of light in the outfit's feelings on top, then the model photo or the drawn
 * pieces on the board, then its name, feeling and short date.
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
  /** smaller and no badges (the Today strip) */
  compact?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { entry, index } = item;
  const moods = useMemo(() => moodsOf(entry.rec.emotions), [entry.rec.emotions]);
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
      style={({ pressed }) => [styles.card, { width }, picked && styles.cardOn, pressed && { opacity: 0.85 }]}>
      <LinearGradient colors={[C.paper2, C.paper3]} style={[StyleSheet.absoluteFill, { borderRadius: R.card, zIndex: -1 }]} pointerEvents="none" />
      {/* the outfit's feelings as a small strip of light */}
      <MoodLight moods={moods} seed={seedOf(`${entry.id}:${index}`)} horizon={0.75} height={compact ? 48 : 56} animate={false} />
      <View style={[styles.board, { height: Math.round(width * 0.86) }]}>
        {photo ? (
          <Image source={{ uri: photo }} style={StyleSheet.absoluteFill} contentFit="cover" contentPosition="top" />
        ) : (
          <MiniBoard outfit={o} size={width} />
        )}
        {!compact && (own || (saved && !selecting)) ? (
          <View style={styles.badges}>
            {own && (
              <View style={styles.badge}>
                <HangerIcon size={13} color={C.boardInk} />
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
      <View style={styles.meta}>
        <Txt v="title" numberOfLines={1}>
          {o.title}
        </Txt>
        <View style={styles.sub}>
          <Txt v="tiny" color={C.muted} numberOfLines={1} style={{ flexShrink: 1 }}>
            {t.emotion[entry.rec.dominant]}
          </Txt>
          <Txt v="tiny" color={C.muted} numberOfLines={1}>
            {shortDate(entry.createdAt, locale)}
          </Txt>
        </View>
      </View>
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { zIndex: 0, borderRadius: R.card, overflow: 'hidden', borderWidth: 2, borderColor: 'transparent', ...lit(C) },
    cardOn: { borderColor: C.accent },
    board: { backgroundColor: C.board, overflow: 'hidden' },
    meta: { paddingHorizontal: 12, paddingTop: 10, paddingBottom: 14 },
    sub: { flexDirection: 'row', justifyContent: 'space-between', gap: 8, marginTop: 2 },
    badges: { position: 'absolute', top: 8, left: 8, flexDirection: 'row', gap: 4 },
    badge: {
      width: 24,
      height: 24,
      borderRadius: 12,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: C.photoFrame,
    },
    check: { position: 'absolute', top: 8, right: 8 },
  }),
);
