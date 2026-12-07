import { Image } from 'expo-image';
import { useState } from 'react';
import { type NativeScrollEvent, type NativeSyntheticEvent, ScrollView, StyleSheet, View } from 'react-native';

import { Txt } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Outfit } from '@/lib/types';

interface Page {
  key: string;
  uri: string;
  kind: 'model' | 'piece';
  name?: string;
  hex?: string;
}

/**
 * Shop-style gallery: the outfit on a model first, then each piece on a clean white background.
 * Swipe sideways to move between them.
 */
export function LookGallery({
  model,
  outfit,
  pieces,
  own,
}: {
  model: string;
  outfit: Outfit;
  pieces?: (string | null)[];
  own: Record<string, string>; // wardrobe id -> cut-out (or photo) of the user's own piece
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [w, setW] = useState(0);
  const [page, setPage] = useState(0);

  const pages: Page[] = [{ key: 'model', uri: model, kind: 'model' }];
  outfit.items.forEach((it, i) => {
    const uri = pieces?.[i] ?? (it.wardrobe_id ? own[it.wardrobe_id] : undefined);
    if (uri) pages.push({ key: `p${i}`, uri, kind: 'piece', name: it.name, hex: it.color_hex });
  });

  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    if (w) setPage(Math.round(e.nativeEvent.contentOffset.x / w));
  };

  return (
    <View>
      <View style={styles.frame} onLayout={(e) => setW(e.nativeEvent.layout.width)}>
        {w > 0 && (
          <ScrollView
            horizontal
            pagingEnabled
            showsHorizontalScrollIndicator={false}
            onScroll={onScroll}
            scrollEventThrottle={32}
            accessibilityLabel={t.galleryHint}>
            {pages.map((p) => (
              <View key={p.key} style={[{ width: w }, styles.page, p.kind === 'piece' && styles.white]}>
                <Image
                  source={{ uri: p.uri }}
                  style={p.kind === 'model' ? StyleSheet.absoluteFill : styles.pieceImg}
                  contentFit={p.kind === 'model' ? 'cover' : 'contain'}
                  accessibilityLabel={p.name ?? outfit.title}
                />
                {p.kind === 'piece' && (
                  <View style={styles.caption}>
                    <View style={[styles.swatch, { backgroundColor: p.hex }]} />
                    <Txt v="smallSemi" color="#141414" numberOfLines={1} style={{ flex: 1 }}>
                      {p.name}
                    </Txt>
                  </View>
                )}
              </View>
            ))}
          </ScrollView>
        )}
        {pages.length > 1 && (
          <View style={styles.count}>
            <Txt v="tiny" color="#141414">
              {page + 1} / {pages.length}
            </Txt>
          </View>
        )}
      </View>
      {pages.length > 1 && (
        <View style={styles.dots}>
          {pages.map((p, i) => (
            <View key={p.key} style={[styles.dot, i === page && { backgroundColor: C.text, width: 16 }]} />
          ))}
        </View>
      )}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    frame: { width: '100%', aspectRatio: 0.75, borderRadius: R.board, overflow: 'hidden', backgroundColor: C.board },
    page: { height: '100%', alignItems: 'center', justifyContent: 'center' },
    white: { backgroundColor: '#FFFFFF' },
    pieceImg: { width: '82%', height: '72%' },
    caption: { position: 'absolute', left: S.lg, right: S.lg, bottom: S.lg, flexDirection: 'row', alignItems: 'center', gap: S.sm },
    swatch: { width: 14, height: 14, borderRadius: 7, borderWidth: StyleSheet.hairlineWidth, borderColor: '#00000033' },
    count: { position: 'absolute', top: S.md, right: S.md, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, backgroundColor: '#FFFFFFD9' },
    dots: { flexDirection: 'row', justifyContent: 'center', gap: 6, marginTop: S.md },
    dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: C.line },
  }),
);
