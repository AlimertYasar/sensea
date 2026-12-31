import Feather from '@expo/vector-icons/Feather';
import { router, useLocalSearchParams, useScrollToTop } from 'expo-router';
import { useMemo, useRef, useState } from 'react';
import { FlatList, Pressable, ScrollView, StyleSheet, TextInput, useWindowDimensions, View } from 'react-native';

import { OutfitCard } from '@/components/OutfitCard';
import { PublishSheet } from '@/components/PublishSheet';
import { confirmDelete, SelectBar, SelectToggle, useSelection } from '@/components/Selection';
import { BrandBar } from '@/components/BrandBar';
import { Button, Chip, Screen, Segmented, Txt } from '@/components/ui';
import { needAi } from '@/lib/askAi';
import { EMOTION_COLOR } from '@/lib/catalog';
import { canShare } from '@/lib/discover';
import { letGo } from '@/lib/discoverStore';
import { fmt, useLocale, useT } from '@/lib/i18n';
import {
  allOutfits,
  facets,
  filterActive,
  filterOutfits,
  hasPhoto,
  isSaved,
  monthRows,
  NO_FILTER,
  outfitHref,
  type GridRow,
  type OutfitFilter,
  type OutfitRef,
  searchOutfits,
} from '@/lib/journal';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { useStore } from '@/lib/store';
import { R, S, T, makeStyles, useColors } from '@/lib/theme';
import type { EmotionKey, Occasion } from '@/lib/types';

const GAP = 12;
type Tab = 'all' | 'saved';

const keyOf = (r: OutfitRef) => `${r.entry.id}:${r.index}`;
const parseKey = (k: string) => ({ id: k.split(':')[0], index: Number(k.split(':')[1]) });
const toggle = <T,>(list: T[], v: T) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

/** "My outfits": every outfit (All) or only the saved ones (Saved), with filters, search and select mode. */
export default function MyOutfits() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const lc = locale === 'tr' ? 'tr-TR' : 'en-GB';
  const params = useLocalSearchParams<{ tab?: string }>();
  const [tab, setTab] = useState<Tab>(params.tab === 'saved' ? 'saved' : 'all');
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<OutfitFilter>(NO_FILTER);
  const entries = useStore((s) => s.entries);
  const unsave = useStore((s) => s.unsave);
  const saveMany = useStore((s) => s.saveMany);
  const removeEntries = useStore((s) => s.removeEntries);
  const sel = useSelection();
  const [publishing, setPublishing] = useState(false);
  const listRef = useRef<FlatList<GridRow>>(null);
  useScrollToTop(listRef); // tapping the open tab again
  const { width } = useWindowDimensions();
  const cardW = Math.floor((Math.min(width, 640) - S.gutter * 2 - GAP) / 2);

  const all = useMemo(() => allOutfits(entries), [entries]);
  const savedCount = useMemo(() => all.filter((r) => isSaved(r.entry, r.index)).length, [all]);
  const base = useMemo(() => (tab === 'saved' ? all.filter((r) => isSaved(r.entry, r.index)) : all), [all, tab]);
  const chips = useMemo(() => facets(base), [base]);
  const list = useMemo(() => searchOutfits(filterOutfits(base, filter), query), [base, filter, query]);
  const rows = useMemo(() => monthRows(list), [list]);
  const narrowed = filterActive(filter) || query.trim().length > 0;

  const switchTab = (k: Tab) => {
    setTab(k);
    sel.stop();
  };
  const clear = () => {
    setFilter(NO_FILTER);
    setQuery('');
  };
  const open = (r: OutfitRef) => router.push(outfitHref(r));

  const picked = sel.picked.map(parseKey);
  const pickedEntries = [...new Set(picked.map((p) => p.id))];
  const byId = useMemo(() => new Map(entries.map((e) => [e.id, e])), [entries]);
  const pickedSaved = picked.filter((p) => {
    const e = byId.get(p.id);
    return !!e && isSaved(e, p.index);
  });
  // one outfit picked: it can be shared from here too
  const first = picked.length === 1 ? byId.get(picked[0].id) : undefined;
  const sharable = useDiscoverOpen() && !!first && canShare(first);
  const pickedUnsaved = picked.length - pickedSaved.length;

  const renderRow = ({ item }: { item: GridRow }) =>
    item.kind === 'month' ? (
      <View style={styles.month}>
        <Txt v="h2" accessibilityRole="header" style={{ textTransform: 'capitalize' }}>
          {new Date(item.ts).toLocaleDateString(lc, { month: 'long' })}
        </Txt>
        <Txt v="small" color={C.muted}>
          {new Date(item.ts).getFullYear()}
        </Txt>
      </View>
    ) : (
      <View style={styles.row}>
        {item.cards.map((r) => {
          const k = keyOf(r);
          return (
            <OutfitCard
              key={k}
              item={r}
              width={cardW}
              tall={item.cards.some(hasPhoto)}
              selecting={sel.selecting}
              picked={sel.picked.includes(k)}
              onPress={() => (sel.selecting ? sel.toggle(k) : open(r))}
              onLongPress={() => sel.start(k)}
            />
          );
        })}
      </View>
    );

  const header = (
    <View>
      <BrandBar right={base.length > 0 ? <SelectToggle on={sel.selecting} onPress={() => (sel.selecting ? sel.stop() : sel.start())} /> : undefined} />
      <Txt v="display" accessibilityRole="header" style={{ marginTop: S.md }}>
        {t.myOutfits}
      </Txt>
      <View style={{ marginTop: S.lg }}>
        <Segmented<Tab>
          options={[
            { key: 'all', label: `${t.outfitsAll} ${all.length}` },
            { key: 'saved', label: `${t.outfitsSaved} ${savedCount}` },
          ]}
          value={tab}
          onChange={switchTab}
        />
      </View>

      {base.length > 0 && (
        <>
          <View style={styles.search}>
            <Feather name="search" size={20} color={C.muted} />
            <TextInput
              keyboardAppearance={C.scheme}
              value={query}
              onChangeText={setQuery}
              placeholder={t.outfitsSearch}
              placeholderTextColor={C.muted}
              style={styles.searchInput}
              accessibilityLabel={t.outfitsSearch}
              returnKeyType="search"
              autoCorrect={false}
              autoComplete="off"
            />
            {query ? (
              <Pressable accessibilityRole="button" accessibilityLabel={t.outfitsClear} onPress={() => setQuery('')} style={styles.clearX}>
                <Feather name="x" size={18} color={C.muted} />
              </Pressable>
            ) : null}
          </View>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            style={styles.rail}
            contentContainerStyle={styles.railIn}
            accessibilityLabel={t.outfitsFilters}>
            {filterActive(filter) && (
              <Pressable
                accessibilityRole="button"
                onPress={() => setFilter(NO_FILTER)}
                style={({ pressed }) => [styles.clear, pressed && { opacity: 0.7 }]}>
                <Feather name="x" size={14} color={C.ink} />
                <Txt v="smallSemi">{t.outfitsClear}</Txt>
              </Pressable>
            )}
            {chips.emotions.map((k: EmotionKey) => (
              <Chip
                key={k}
                label={t.emotion[k]}
                dot={EMOTION_COLOR[k]}
                selected={filter.emotions.includes(k)}
                onPress={() => setFilter((f) => ({ ...f, emotions: toggle(f.emotions, k) }))}
              />
            ))}
            {chips.occasions.map((k: Occasion) => (
              <Chip
                key={k}
                label={t.occasion[k]}
                selected={filter.occasions.includes(k)}
                onPress={() => setFilter((f) => ({ ...f, occasions: toggle(f.occasions, k) }))}
              />
            ))}
            {(chips.photo || filter.photo) && (
              <Chip label={t.outfitsPhoto} selected={filter.photo} onPress={() => setFilter((f) => ({ ...f, photo: !f.photo }))} />
            )}
            {(chips.wardrobe || filter.wardrobe) && (
              <Chip
                label={t.outfitsWardrobe}
                selected={filter.wardrobe}
                onPress={() => setFilter((f) => ({ ...f, wardrobe: !f.wardrobe }))}
              />
            )}
          </ScrollView>
          {narrowed && (
            <Txt v="small" color={C.muted} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
              {fmt(t.savedCount, { n: list.length })}
            </Txt>
          )}
        </>
      )}
      {sel.selecting && (
        <SelectBar count={sel.picked.length} total={list.length} onAll={(on) => sel.setPicked(on ? list.map(keyOf) : [])} />
      )}
    </View>
  );

  const empty =
    base.length === 0 ? (
      <View style={styles.empty}>
        <Feather name={tab === 'saved' ? 'heart' : 'grid'} size={24} color={C.muted} />
        <Txt v="body" color={C.muted} style={{ textAlign: 'center' }}>
          {tab === 'saved' ? t.favEmpty : t.outfitsEmpty}
        </Txt>
        {tab === 'all' && <Button label={t.outfitsCreate} kind="ghost" onPress={() => router.push('/')} style={{ alignSelf: 'stretch' }} />}
      </View>
    ) : (
      <View style={styles.empty}>
        <Feather name="search" size={24} color={C.muted} />
        <Txt v="body" color={C.muted} style={{ textAlign: 'center' }}>
          {t.outfitsNoMatch}
        </Txt>
        {narrowed && <Button label={t.outfitsClear} kind="ghost" onPress={clear} style={{ alignSelf: 'stretch' }} />}
      </View>
    );

  const footer =
    sel.selecting && sel.picked.length > 0 ? (
      <View style={{ gap: S.sm }}>
        {pickedUnsaved > 0 && (
          <Button
            label={fmt(t.saveSelected, { n: pickedUnsaved })}
            icon="heart"
            kind="ghost"
            onPress={() => {
              saveMany(picked);
              sel.stop();
            }}
          />
        )}
        {pickedSaved.length > 0 && (
          <Button
            label={fmt(t.unsaveSelected, { n: pickedSaved.length })}
            icon="heart"
            kind="ghost"
            onPress={() => {
              // a copy from Discover is only here because it was saved: it goes altogether
              const copies = entries.filter((e) => e.discover?.kind === 'saved' && pickedSaved.some((p) => p.id === e.id));
              letGo(copies);
              removeEntries(copies.map((e) => e.id));
              unsave(pickedSaved);
              sel.stop();
            }}
          />
        )}
        {sharable && <Button label={t.shareDiscover} icon="compass" kind="ghost" onPress={() => void needAi('share').then((ok) => ok && setPublishing(true))} />}
        <Button label={fmt(t.deleteSelected, { n: pickedEntries.length })} icon="trash-2" kind="ghost" danger onPress={() => confirmDelete(pickedEntries, t, sel.stop)} />
      </View>
    ) : undefined;

  return (
    <Screen scroll={false} contentStyle={{ paddingBottom: 0, paddingHorizontal: 0 }} footer={footer}>
      <FlatList
        ref={listRef}
        data={rows}
        keyExtractor={(r) => r.key}
        renderItem={renderRow}
        ListHeaderComponent={header}
        ListEmptyComponent={empty}
        contentContainerStyle={{ paddingBottom: 48, paddingHorizontal: S.gutter }}
        showsVerticalScrollIndicator={false}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        initialNumToRender={8}
        windowSize={7}
      />
      {first && sharable && <PublishSheet entry={first} index={picked[0].index} open={publishing} onClose={() => setPublishing(false)} />}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    row: { flexDirection: 'row', columnGap: GAP, marginBottom: GAP },
    month: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between', marginTop: S.xl, marginBottom: S.md },
    search: {
      marginTop: S.lg,
      flexDirection: 'row',
      alignItems: 'center',
      gap: 10,
      minHeight: 48,
      paddingLeft: S.lg,
      paddingRight: S.xs,
      borderRadius: R.pill,
      borderWidth: 1,
      borderColor: C.rule,
      backgroundColor: C.paper2,
    },
    searchInput: { flex: 1, minHeight: 46, color: C.ink, ...T.body },
    clearX: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
    rail: { marginTop: S.md, marginHorizontal: -S.gutter, flexGrow: 0 },
    railIn: { gap: 8, paddingHorizontal: S.gutter, paddingVertical: 2 },
    clear: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 6,
      minHeight: 44,
      paddingHorizontal: 16,
      borderRadius: R.pill,
      borderWidth: 1,
      borderColor: C.ink,
    },
    empty: { alignItems: 'center', gap: S.md, paddingVertical: 64, paddingHorizontal: S.xl },
  }),
);
