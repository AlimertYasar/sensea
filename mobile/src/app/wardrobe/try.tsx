import { Image } from 'expo-image';
import { Redirect, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { PiecePic } from '@/components/PiecePic';
import { ReportLink, ReportSheet } from '@/components/ReportSheet';
import { confirmDelete } from '@/components/Selection';
import { Button, IconButton, Screen, Txt } from '@/components/ui';
import { useWardrobeOpen } from '@/lib/access';
import { useLocale, useT } from '@/lib/i18n';
import { goBack, openTab } from '@/lib/openTab';
import { newId, useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import { dress, openLook } from '@/lib/tryonStore';

/** A saved try-on, opened from "My outfits": the photo, how faithful each piece came out, and going on from it. */
export default function SavedTryOn() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const insets = useSafeAreaInsets();
  const { width, height } = useWindowDimensions();
  const { id } = useLocalSearchParams<{ id?: string }>();
  const entry = useStore((s) => s.entries.find((e) => e.id === id && e.tryon));
  const wardrobe = useStore((s) => s.wardrobe);
  const wardrobeIsOpen = useWardrobeOpen();
  const locale = useLocale();
  const fit = useStore((s) => s.profile.fit);
  const [reporting, setReporting] = useState(false);
  if (!entry) return <Redirect href="/saved" />;

  const photo = entry.renders?.[0];
  const outfit = entry.rec.outfits[0];
  const verdicts = entry.tryon!.pieces;
  const pieces = outfit.items.map((it) => wardrobe.find((w) => w.id === it.wardrobe_id));
  const w = Math.min(width, 640);

  const noteFor = (pieceId?: string | null) => {
    const v = verdicts.find((x) => x.id === pieceId);
    if (!v?.verdict) return t.tryonUnchecked;
    if (v.verdict === 'ok') return t.tryonOk;
    return v.note || (v.verdict === 'minor' ? t.tryonMinor : t.tryonWrong);
  };
  const canGoOn = !!photo && wardrobeIsOpen && pieces.every(Boolean);
  const close = () => goBack('/saved');
  const goOn = () => {
    openLook({ pieces: pieces.flatMap((p) => p ?? []), image: photo!, verdicts, open: entry.tryon!.open, tuck: entry.tryon!.tuck }, entry.id);
    openTab(`/wardrobe?tab=try&at=${newId()}`);
  };

  // it was reported as broken: the same look again, free, on the try-on tab
  const redraw = (imageId: string) => {
    goOn();
    void dress(pieces.flatMap((p) => p ?? []), fit, locale, entry.tryon!.open, entry.tryon!.tuck, imageId);
  };

  return (
    <Screen edges={['bottom']}>
      <View style={[styles.photo, { height: Math.round(Math.min((w * 4) / 3, height * 0.72)) }]}>
        {photo ? (
          <Image source={{ uri: photo }} style={StyleSheet.absoluteFill} contentFit="cover" contentPosition="top" accessibilityLabel={outfit.title} />
        ) : (
          <Txt v="small" color={C.boardInk} style={{ textAlign: 'center', maxWidth: 260 }}>
            {t.tryonNoPhoto}
          </Txt>
        )}
        <View style={[styles.back, { top: insets.top + S.sm }]}>
          <IconButton icon="chevron-left" label={t.back} onPress={close} />
        </View>
      </View>

      {/* going on needs the photo and every piece still in the wardrobe */}
      {canGoOn && <Button label={t.tryonContinue} onPress={goOn} style={{ marginTop: S.lg }} />}

      <View style={styles.rows}>
        {outfit.items.map((it, i) => (
          <View key={it.wardrobe_id ?? it.name} style={styles.row}>
            <PiecePic item={pieces[i]} style={styles.rowPic} />
            <View style={{ flex: 1 }}>
              <Txt v="body" numberOfLines={2}>
                {it.name}
              </Txt>
              <Txt v="tiny" color={C.muted}>
                {pieces[i] ? noteFor(it.wardrobe_id) : t.tryonGone}
              </Txt>
            </View>
          </View>
        ))}
      </View>
      <Txt v="tiny" color={C.muted} style={{ marginTop: S.lg }}>
        {t.tryonNote}
      </Txt>
      <View style={styles.links}>
        <View>
          <ReportLink label={t.reportImage} onPress={() => setReporting(true)} />
        </View>
        <Pressable accessibilityRole="button" onPress={() => confirmDelete([entry.id], t, close)} style={styles.delete}>
          <Txt v="tiny" color={C.muted} style={{ textDecorationLine: 'underline' }}>
            {t.delete}
          </Txt>
        </Pressable>
      </View>
      <ReportSheet target={reporting ? 'image' : null} onClose={() => setReporting(false)} entry={entry} outfit={outfit} index={0} onRedraw={canGoOn ? redraw : undefined} />
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    photo: { marginHorizontal: -S.gutter, backgroundColor: C.board, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
    back: { position: 'absolute', left: S.md, borderRadius: R.pill, backgroundColor: C.paper },
    delete: { minHeight: 44, minWidth: 44, alignItems: 'flex-end', justifyContent: 'center' },
    links: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.sm, minHeight: 44 },
    rows: { marginTop: S.lg, borderTopWidth: 1, borderTopColor: C.rule },
    row: { flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: S.md, borderBottomWidth: 1, borderBottomColor: C.rule },
    rowPic: { width: 52, height: 60, borderRadius: 12 },
  }),
);
