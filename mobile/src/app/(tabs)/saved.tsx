import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { useMemo } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';

import { Garment } from '@/components/garments';
import { MoodSwatch } from '@/components/MoodSwatch';
import { Check, confirmDelete, SelectBar, SelectToggle, useSelection } from '@/components/Selection';
import { Button, Screen, TopBar, Txt } from '@/components/ui';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { savedOutfits } from '@/lib/journal';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Outfit } from '@/lib/types';

const GAP = 12;
const ORDER = ['outer', 'top', 'one_piece', 'bottom', 'shoes', 'accessory'];

/** "Saved": every outfit with a filled heart, as a two-column grid. */
export default function Saved() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const lc = locale === 'tr' ? 'tr-TR' : 'en-GB';
  const entries = useStore((s) => s.entries);
  const unsave = useStore((s) => s.unsave);
  const list = useMemo(() => savedOutfits(entries), [entries]);
  const sel = useSelection();
  const { width } = useWindowDimensions();
  const cardW = Math.floor((Math.min(width, 640) - S.gutter * 2 - GAP) / 2);
  const keyOf = (id: string, i: number) => `${id}:${i}`;

  const pickedEntries = [...new Set(sel.picked.map((k) => k.split(':')[0]))];

  return (
    <Screen>
      <TopBar
        right={list.length > 0 ? <SelectToggle on={sel.selecting} onPress={() => (sel.selecting ? sel.stop() : sel.start())} /> : undefined}
      />
      <Txt v="h1" accessibilityRole="header">
        {t.favorites}
      </Txt>
      <Txt v="small" color={C.textDim} style={{ marginTop: S.xs, marginBottom: S.lg }}>
        {list.length ? fmt(t.savedCount, { n: list.length }) : ''}
      </Txt>
      {sel.selecting && (
        <SelectBar
          count={sel.picked.length}
          total={list.length}
          onAll={(all) => sel.setPicked(all ? list.map((x) => keyOf(x.entry.id, x.index)) : [])}
        />
      )}

      {list.length === 0 ? (
        <View style={styles.empty}>
          <Feather name="heart" size={24} color={C.textFaint} />
          <Txt v="body" color={C.textDim} style={{ textAlign: 'center' }}>
            {t.favEmpty}
          </Txt>
        </View>
      ) : (
        <View style={styles.grid}>
          {list.map(({ entry, index }) => {
            const o = entry.rec.outfits[index];
            const k = keyOf(entry.id, index);
            const on = sel.picked.includes(k);
            return (
              <Pressable
                key={k}
                onPress={() =>
                  sel.selecting ? sel.toggle(k) : router.push({ pathname: '/result/[id]', params: { id: entry.id, o: String(index) } })
                }
                onLongPress={() => sel.start(k)}
                accessibilityState={sel.selecting ? { checked: on } : undefined}
                accessibilityLabel={`${t.emotion[entry.rec.dominant]}, ${o.title}`}
                style={({ pressed }) => [{ width: cardW }, pressed && { opacity: 0.8 }]}>
                <View style={[styles.board, { height: cardW * 1.1 }, on && styles.boardOn]}>
                  <MiniBoard outfit={o} size={cardW} />
                  <MoodSwatch emotions={entry.rec.emotions} height={6} radius={0} style={styles.mood} />
                  {sel.selecting && (
                    <View style={styles.check}>
                      <Check on={on} />
                    </View>
                  )}
                </View>
                <Txt v="smallSemi" numberOfLines={1} style={{ marginTop: S.sm }}>
                  {o.title}
                </Txt>
                <Txt v="tiny" color={C.textDim} numberOfLines={1}>
                  {t.emotion[entry.rec.dominant]} · {new Date(entry.createdAt).toLocaleDateString(lc, { day: 'numeric', month: 'short' })}
                </Txt>
              </Pressable>
            );
          })}
        </View>
      )}

      {sel.selecting && sel.picked.length > 0 && (
        <View style={{ gap: S.sm, marginTop: S.xl }}>
          <Button
            label={fmt(t.unsaveSelected, { n: sel.picked.length })}
            icon="heart"
            kind="ghost"
            onPress={() => {
              unsave(sel.picked.map((k) => ({ id: k.split(':')[0], index: Number(k.split(':')[1]) })));
              sel.stop();
            }}
          />
          <Button
            label={fmt(t.deleteSelected, { n: pickedEntries.length })}
            icon="trash-2"
            onPress={() => confirmDelete(pickedEntries, t, sel.stop)}
          />
        </View>
      )}
    </Screen>
  );
}

/** The outfit's pieces laid out small: up to four, two by two. */
function MiniBoard({ outfit, size }: { outfit: Outfit; size: number }) {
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

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: GAP, rowGap: S.lg },
    board: { borderRadius: R.card, backgroundColor: C.board, overflow: 'hidden', borderWidth: 2, borderColor: 'transparent' },
    boardOn: { borderColor: C.text },
    mood: { position: 'absolute', left: 0, right: 0, top: 0 },
    check: { position: 'absolute', top: 10, right: 10 },
    empty: { alignItems: 'center', gap: S.md, paddingVertical: 64, paddingHorizontal: S.xl },
  }),
);
