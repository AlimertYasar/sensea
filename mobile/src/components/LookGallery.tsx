import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { useRef, useState } from 'react';
import { Animated, Platform, Pressable, StyleSheet, View } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';

import { Garment } from '@/components/garments';
import { Txt } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { isOwnPiece } from '@/lib/journal';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Outfit, Pattern } from '@/lib/types';

interface Page {
  key: string;
  /** none: the app's own fabric photo of that kind, in the piece's colour */
  uri?: string;
  type?: string;
  kind: 'model' | 'piece';
  name?: string;
  hex?: string;
  pattern?: Pattern | null;
  mine?: boolean;
}

/** Model photo + each piece. Missing pieces = the photo was made before piece shots existed. */
export function hasPieces(pieces?: (string | null)[]) {
  return !!pieces?.some(Boolean);
}

/**
 * Shop-style gallery: the outfit on a model first, then each piece on a clean white background.
 * Swipe sideways (or tap the arrows); pages ease in with a slight zoom and fade.
 */
export function LookGallery({
  model,
  outfit,
  pieces,
  own,
  tags,
}: {
  model: string;
  outfit: Outfit;
  pieces?: (string | null)[];
  own: Record<string, string>; // wardrobe id -> cut-out (or photo) of the user's own piece
  /** label each piece "From your wardrobe" / "Suggestion" (wardrobe outfits) */
  tags?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [w, setW] = useState(0);
  const [page, setPage] = useState(0);
  const [x] = useState(() => new Animated.Value(0));
  const scroller = useRef<any>(null);
  const still = useReducedMotion();

  const pages: Page[] = [{ key: 'model', uri: model, kind: 'model' }];
  outfit.items.forEach((it, i) => {
    const uri = pieces?.[i] ?? (it.wardrobe_id ? own[it.wardrobe_id] : undefined);
    pages.push({ key: `p${i}`, uri, type: it.type, kind: 'piece', name: it.name, hex: it.color_hex, pattern: it.pattern, mine: isOwnPiece(it) });
  });

  const go = (to: number) => {
    const n = Math.max(0, Math.min(pages.length - 1, to));
    scroller.current?.scrollTo({ x: n * w, animated: !still });
    setPage(n);
  };

  return (
    <View>
      <View style={styles.frame} onLayout={(e) => setW(e.nativeEvent.layout.width)}>
        {w > 0 && (
          <Animated.ScrollView
            ref={scroller}
            horizontal
            pagingEnabled
            decelerationRate="fast"
            showsHorizontalScrollIndicator={false}
            scrollEventThrottle={16}
            onScroll={Animated.event([{ nativeEvent: { contentOffset: { x } } }], {
              useNativeDriver: Platform.OS !== 'web',
              listener: (e: any) => setPage(Math.round(e.nativeEvent.contentOffset.x / w)),
            })}
            accessibilityLabel={t.galleryHint}>
            {pages.map((p, i) => {
              const range = [(i - 1) * w, i * w, (i + 1) * w];
              const scale = x.interpolate({ inputRange: range, outputRange: [0.92, 1, 0.92], extrapolate: 'clamp' });
              const opacity = x.interpolate({ inputRange: range, outputRange: [0.5, 1, 0.5], extrapolate: 'clamp' });
              return (
                <View key={p.key} style={[{ width: w }, styles.page, p.kind === 'piece' && styles.white]}>
                  <Animated.View style={[p.kind === 'model' ? StyleSheet.absoluteFill : styles.pieceBox, { opacity, transform: [{ scale }] }]}>
                    {p.uri ? (
                      <Image
                        source={{ uri: p.uri }}
                        style={StyleSheet.absoluteFill}
                        contentFit={p.kind === 'model' ? 'cover' : 'contain'}
                        transition={200}
                        accessibilityLabel={p.name ?? outfit.title}
                      />
                    ) : (
                      <Garment type={p.type!} color={p.hex!} pattern={p.pattern} size={Math.min(w * 0.82, (w / 0.75) * 0.72)} />
                    )}
                  </Animated.View>
                  {p.kind === 'piece' && (
                    <View style={styles.caption}>
                      <View style={[styles.swatch, { backgroundColor: p.hex }]} />
                      <Txt v="smallSemi" color="#141414" numberOfLines={1} style={{ flex: 1 }}>
                        {p.name}
                      </Txt>
                      {tags && (
                        <Txt v="tiny" color="#5C5A55" numberOfLines={1}>
                          {p.mine ? t.pieceOwn : t.pieceAi}
                        </Txt>
                      )}
                    </View>
                  )}
                </View>
              );
            })}
          </Animated.ScrollView>
        )}
        {pages.length > 1 && (
          <>
            <View style={styles.count}>
              <Txt v="tiny" color="#141414">
                {page + 1} / {pages.length}
              </Txt>
            </View>
            {page > 0 && (
              <Pressable accessibilityRole="button" accessibilityLabel={t.galleryPrev} onPress={() => go(page - 1)} style={[styles.arrow, { left: 4 }]}>
                <View style={styles.arrowCap}>
                  <Feather name="chevron-left" size={20} color="#141414" />
                </View>
              </Pressable>
            )}
            {page < pages.length - 1 && (
              <Pressable accessibilityRole="button" accessibilityLabel={t.galleryNext} onPress={() => go(page + 1)} style={[styles.arrow, { right: 4 }]}>
                <View style={styles.arrowCap}>
                  <Feather name="chevron-right" size={20} color="#141414" />
                </View>
              </Pressable>
            )}
          </>
        )}
      </View>
      {pages.length > 1 && (
        // a screen reader has the arrows and the counter; the dots would only repeat them
        <View style={styles.dots} aria-hidden accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
          {pages.map((p, i) => (
            <Pressable key={p.key} onPress={() => go(i)} hitSlop={6} tabIndex={-1}>
              <View style={[styles.dot, i === page && { backgroundColor: C.text, width: 16 }]} />
            </Pressable>
          ))}
        </View>
      )}
      {pages.length > 1 && page === 0 && (
        <Txt v="tiny" color={C.textFaint} style={{ textAlign: 'center', marginTop: 6 }}>
          {t.galleryHint}
        </Txt>
      )}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    frame: { width: '100%', aspectRatio: 0.75, borderRadius: R.board, overflow: 'hidden', backgroundColor: C.board },
    page: { height: '100%', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
    white: { backgroundColor: '#FFFFFF' },
    pieceBox: { width: '82%', height: '72%', alignItems: 'center', justifyContent: 'center' },
    caption: { position: 'absolute', left: S.lg, right: S.lg, bottom: S.lg, flexDirection: 'row', alignItems: 'center', gap: S.sm },
    swatch: { width: 14, height: 14, borderRadius: 7, borderWidth: StyleSheet.hairlineWidth, borderColor: '#00000033' },
    count: { position: 'absolute', top: S.md, right: S.md, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, backgroundColor: '#FFFFFFE6', borderWidth: 1, borderColor: '#0000001A' },
    arrow: {
      position: 'absolute',
      top: '50%',
      marginTop: -22,
      width: 44,
      height: 44,
      alignItems: 'center',
      justifyContent: 'center',
    },
    arrowCap: {
      width: 36,
      height: 36,
      borderRadius: 18,
      backgroundColor: '#FFFFFFE6',
      borderWidth: 1,
      borderColor: '#0000001A',
      alignItems: 'center',
      justifyContent: 'center',
    },
    dots: { flexDirection: 'row', justifyContent: 'center', gap: 6, marginTop: S.md },
    dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: C.line },
  }),
);
