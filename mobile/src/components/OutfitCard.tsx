import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { memo, useRef, useState } from 'react';
import { Pressable, ScrollView, type ScrollViewInstance, StyleSheet, View } from 'react-native';

import { useReducedMotion } from 'react-native-reanimated';

import { useLocale, useT } from '@/lib/i18n';
import { fromWardrobe, hasFeeling, isSaved, type OutfitRef } from '@/lib/journal';
import { HEART, R, lit, makeStyles, useColors } from '@/lib/theme';
import type { Outfit } from '@/lib/types';
import { Garment } from './garments';
import { HangerIcon } from './HangerIcon';
import { Check } from './Selection';
import { Tray } from './Tray';
import { TraySeats } from './TraySeats';
import { Txt, useLargeText } from './ui';

/** The outfit's pieces laid out small on the tray: up to four, two by two, the top row a little taller. */
export const MiniBoard = memo(function MiniBoard({ outfit, size, height }: { outfit: Outfit; size: number; height: number }) {
  return (
    <View style={{ flex: 1, paddingHorizontal: size * 0.03, paddingVertical: size * 0.02 }}>
      <TraySeats
        items={outfit.items}
        max={4}
        width={size * 0.94}
        height={height - size * 0.04}
        piece={(it, s) => <Garment type={it.type} color={it.color_hex} pattern={it.pattern} size={s} tight />}
      />
    </View>
  );
});

/** Short date: "9 Ara" / "9 Dec". */
export function shortDate(ts: number, locale: string) {
  return new Date(ts).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { day: 'numeric', month: 'short' });
}

/**
 * One outfit as a card: the model photo or its pieces on the board, then its name, feeling and short date.
 * With a model photo the board has two pages, like a post: the photo, then (swiped left) the pieces.
 */
export function OutfitCard({
  item,
  width,
  onPress,
  onLongPress,
  selecting,
  picked,
  compact,
  tall,
}: {
  item: OutfitRef;
  width: number;
  onPress: () => void;
  onLongPress?: () => void;
  selecting?: boolean;
  picked?: boolean;
  /** smaller, no badges and no second page: it sits in a strip that is swiped itself (Today) */
  compact?: boolean;
  /** room for a whole model photo, head to shoes; every card of a row gets the same height */
  tall?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const locale = useLocale();
  const still = useReducedMotion();
  const pager = useRef<ScrollViewInstance>(null);
  const [page, setPage] = useState(0);
  const { entry, index } = item;
  const o = entry.rec.outfits[index];
  if (!o) return null;
  const photo = entry.renders?.[index];
  const boardH = Math.round(width * (tall ? 4 / 3 : 0.86));
  const inner = width - 4; // inside the card's border: a page must match it to snap cleanly
  const swipes = !!photo && !compact;
  const saved = isSaved(entry, index);
  const own = fromWardrobe(item);
  const feeling = entry.tryon ? t.tryonTag : hasFeeling(entry) ? t.emotion[entry.rec.dominant] : entry.discover ? t.discoverFrom : t.plainFrom;
  const picture = <Image source={{ uri: photo }} style={StyleSheet.absoluteFill} contentFit="cover" contentPosition="top" />;
  const pieces = <MiniBoard outfit={o} size={inner} height={boardH} />;
  // the pages take the taps themselves: a scroll view would keep them from the card on some phones
  const pageProps = { onPress, onLongPress, accessible: false, tabIndex: -1 as const, style: { width: inner, height: boardH } };
  const card = (
    <Pressable
      onPress={onPress}
      onLongPress={onLongPress}
      accessibilityRole={selecting ? 'checkbox' : 'button'}
      accessibilityState={selecting ? { checked: !!picked } : undefined}
      aria-checked={selecting ? !!picked : undefined}
      accessibilityLabel={[o.title, feeling, shortDate(entry.createdAt, locale), own && t.pieceOwn, saved && t.saved].filter(Boolean).join(', ')}
      style={({ pressed }) => [styles.card, { width }, picked && styles.cardOn, pressed && { opacity: 0.85 }]}>
      <LinearGradient colors={[C.paper2, C.paper3]} style={[StyleSheet.absoluteFill, { borderRadius: R.card, zIndex: -1 }]} pointerEvents="none" />
      <Tray style={[styles.board, { height: boardH }]}>
        {swipes ? (
          <ScrollView
            ref={pager}
            horizontal
            pagingEnabled
            bounces={false}
            overScrollMode="never"
            showsHorizontalScrollIndicator={false}
            scrollEventThrottle={16}
            onScroll={(e) => setPage(e.nativeEvent.contentOffset.x > inner / 2 ? 1 : 0)}
            style={StyleSheet.absoluteFill}>
            <Pressable {...pageProps}>{picture}</Pressable>
            <Pressable {...pageProps}>{pieces}</Pressable>
          </ScrollView>
        ) : photo ? (
          picture
        ) : (
          pieces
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
      <View style={[styles.meta, tall && styles.metaTall]}>
        <Txt v="title" numberOfLines={large ? 2 : 1}>
          {o.title}
        </Txt>
        <View style={[styles.sub, large && { flexWrap: 'wrap' }]}>
          <Txt v="tiny" color={C.muted} numberOfLines={1} style={{ flexShrink: 1 }}>
            {feeling}
          </Txt>
          <Txt v="tiny" color={C.muted} numberOfLines={1}>
            {shortDate(entry.createdAt, locale)}
          </Txt>
        </View>
      </View>
    </Pressable>
  );
  if (!swipes) return card;
  return (
    <View style={{ width }}>
      {card}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${page ? t.showPhoto : t.showDrawing}, ${o.title}`}
        hitSlop={8}
        onPress={() => pager.current?.scrollTo({ x: page ? 0 : inner, animated: !still })}
        style={[styles.dots, { top: boardH - 14 }]}>
        {[0, 1].map((i) => (
          <View key={i} style={[styles.dot, i === page && styles.dotOn]} />
        ))}
      </Pressable>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { zIndex: 0, borderRadius: R.card, overflow: 'hidden', borderWidth: 2, borderColor: 'transparent', ...lit(C) },
    cardOn: { borderColor: C.accent },
    board: { overflow: 'hidden' },
    meta: { paddingHorizontal: 12, paddingTop: 10, paddingBottom: 14 },
    metaTall: { paddingTop: 18 }, // the page dots sit above the name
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
    dots: { position: 'absolute', alignSelf: 'center', height: 44, minWidth: 44, justifyContent: 'center', paddingTop: 6, flexDirection: 'row', alignItems: 'center', gap: 5 },
    dot: { width: 5, height: 5, borderRadius: 3, backgroundColor: C.ink, opacity: 0.28 },
    dotOn: { opacity: 1 },
    check: { position: 'absolute', top: 8, right: 8 },
  }),
);
