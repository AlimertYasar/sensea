import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { memo, useMemo } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { useLocale, useT } from '@/lib/i18n';
import { fromWardrobe, isSaved, type OutfitRef } from '@/lib/journal';
import { CALM_MOODS, moodsOf, seedOf } from '@/lib/moodLight';
import { HEART, R, lit, makeStyles, useColors } from '@/lib/theme';
import { TOP_ROW, trayRows } from '@/lib/tray';
import type { Outfit } from '@/lib/types';
import { Garment } from './garments';
import { HangerIcon } from './HangerIcon';
import { MoodLight } from './MoodLight';
import { Check } from './Selection';
import { Tray } from './Tray';
import { Txt } from './ui';

/** The outfit's pieces laid out small on the tray: up to four, two by two, the top row a little taller. */
export const MiniBoard = memo(function MiniBoard({ outfit, size }: { outfit: Outfit; size: number }) {
  const rows = trayRows(outfit.items, 4);
  const innerW = size * 0.94;
  const innerH = size * 0.86 - size * 0.04;
  return (
    <View style={{ flex: 1, paddingHorizontal: size * 0.03, paddingVertical: size * 0.02 }}>
      {rows.map((row, r) => {
        if (!row.length) return null;
        const rowH = innerH * (rows[1 - r].length ? (r === 0 ? TOP_ROW : 1 - TOP_ROW) : 1);
        const cellW = innerW / row.length;
        return (
          <View key={r} style={{ height: rowH, flexDirection: 'row' }}>
            {row.map((it, i) => (
              <View key={i} style={{ width: cellW, height: rowH, alignItems: 'center', justifyContent: 'center' }}>
                <Garment type={it.type} color={it.color_hex} size={Math.min(cellW, rowH)} tight />
              </View>
            ))}
          </View>
        );
      })}
    </View>
  );
});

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
  const moods = useMemo(() => (entry.tryon ? CALM_MOODS : moodsOf(entry.rec.emotions)), [entry.tryon, entry.rec.emotions]);
  const o = entry.rec.outfits[index];
  if (!o) return null;
  const photo = entry.renders?.[index];
  const saved = isSaved(entry, index);
  const own = fromWardrobe(item);
  const feeling = entry.tryon ? t.tryonTag : t.emotion[entry.rec.dominant];
  return (
    <Pressable
      onPress={onPress}
      onLongPress={onLongPress}
      accessibilityRole="button"
      accessibilityState={selecting ? { checked: !!picked } : undefined}
      accessibilityLabel={`${o.title}, ${feeling}, ${shortDate(entry.createdAt, locale)}`}
      style={({ pressed }) => [styles.card, { width }, picked && styles.cardOn, pressed && { opacity: 0.85 }]}>
      <LinearGradient colors={[C.paper2, C.paper3]} style={[StyleSheet.absoluteFill, { borderRadius: R.card, zIndex: -1 }]} pointerEvents="none" />
      <Tray style={[styles.board, { height: Math.round(width * 0.86) }]}>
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
      </Tray>
      <View style={styles.meta}>
        <Txt v="title" numberOfLines={1}>
          {o.title}
        </Txt>
        <View style={styles.sub}>
          <Txt v="tiny" color={C.muted} numberOfLines={1} style={{ flexShrink: 1 }}>
            {feeling}
          </Txt>
          <Txt v="tiny" color={C.muted} numberOfLines={1}>
            {shortDate(entry.createdAt, locale)}
          </Txt>
        </View>
      </View>
      {/* the outfit's feelings as a small strip of light along the bottom */}
      <MoodLight moods={moods} seed={seedOf(`${entry.id}:${index}`)} horizon={0.75} height={compact ? 48 : 56} animate={false} />
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { zIndex: 0, borderRadius: R.card, overflow: 'hidden', borderWidth: 2, borderColor: 'transparent', ...lit(C) },
    cardOn: { borderColor: C.accent },
    board: { overflow: 'hidden' },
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
