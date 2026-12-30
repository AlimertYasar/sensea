import Feather from '@expo/vector-icons/Feather';
import { router, useFocusEffect, useScrollToTop } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, FlatList, RefreshControl, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';

import { BrandBar } from '@/components/BrandBar';
import { DiscoverClosed } from '@/components/DiscoverClosed';
import { DiscoverCard } from '@/components/DiscoverCard';
import { Button, Chip, IconButton, Screen, Sheet, Txt } from '@/components/ui';
import { EMOTION_COLOR, EMOTIONS, FITS, OCCASIONS, STYLES } from '@/lib/catalog';
import { relaxed, startFilter, toggled, type FeedFilter, type Share } from '@/lib/discover';
import { like, loadFeed, save, useDiscover } from '@/lib/discoverStore';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { useStore } from '@/lib/store';
import { S, makeStyles, useColors } from '@/lib/theme';
import type { Weather } from '@/lib/types';
import { getWeather } from '@/lib/weather';

const GAP = 12;
type Pick = 'feeling' | 'style' | 'occasion' | 'fit';

/** Keşfet: outfits other people shared, found by how they felt. */
export default function Discover() {
  return useDiscoverOpen() ? <Feed /> : <DiscoverClosed />;
}

function Feed() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const fit = useStore((s) => s.profile.fit);
  const [filter, setFilter] = useState<FeedFilter>(() => startFilter(fit));
  const [weather, setWeather] = useState<Weather | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [sheet, setSheet] = useState<Pick | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [paging, setPaging] = useState(false);
  const shares = useDiscover((d) => d.shares);
  const ids = useDiscover((d) => d.ids);
  const more = useDiscover((d) => d.more);
  const phase = useDiscover((d) => d.phase);
  const relax = useDiscover((d) => d.relax);
  const list = useMemo(() => ids.flatMap((id) => shares[id] ?? []), [ids, shares]);
  const listRef = useRef<FlatList<Share>>(null);
  useScrollToTop(listRef);
  const { width } = useWindowDimensions();
  const cardW = Math.floor((Math.min(width, 640) - S.gutter * 2 - GAP) / 2);

  useFocusEffect(
    useCallback(() => {
      track('discover_view');
    }, []),
  );
  useEffect(() => {
    void loadFeed(filter, weather);
  }, [filter, weather]);

  const change = (f: FeedFilter) => {
    track('discover_filter');
    setNote(null);
    setFilter(f);
  };
  const byWeather = async () => {
    if (filter.weather) return change({ ...filter, weather: false });
    const w = weather ?? (await getWeather(true));
    if (!w) return setNote(t.discoverWeatherOff);
    setWeather(w);
    change({ ...filter, weather: true });
  };
  const refresh = async () => {
    setRefreshing(true);
    await loadFeed(filter, weather);
    setRefreshing(false);
  };
  const next = async () => {
    if (!more || paging || phase !== 'ready') return;
    setPaging(true);
    await loadFeed(filter, weather, true);
    setPaging(false);
  };

  const failed = useCallback(() => setNote(t.errOther), [t]);
  const open = useCallback((s: Share) => router.push({ pathname: '/discover/[id]', params: { id: s.id } }), []);
  const onLike = useCallback((s: Share) => void like(s).catch(failed), [failed]);
  const onSave = useCallback((s: Share) => void save(s, !s.saved, t.garment).catch(failed), [failed, t]);

  const names = (words: string[]) => (words.length > 1 ? `${words[0]} +${words.length - 1}` : words[0]);
  const narrowed = filter.emotions.length + filter.styles.length + filter.occasions.length > 0 || filter.weather || filter.fit !== null;
  const head =
    filter.emotions.length === 1
      ? fmt(t.discoverHeadFor, { feeling: t.emotion[filter.emotions[0]].toLocaleLowerCase(locale) })
      : t.discoverHead;

  const header = (
    <View>
      <BrandBar right={<IconButton icon="user" label={t.myShares} onPress={() => router.push('/discover/mine')} />} />
      <Txt v="display" accessibilityRole="header" style={{ marginTop: S.md }}>
        {t.discover}
      </Txt>
      <Txt v="lead" color={C.muted} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
        {head}
      </Txt>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.rail} contentContainerStyle={styles.railIn} accessibilityLabel={t.discoverFilters}>
        <Chip
          label={filter.emotions.length ? names(filter.emotions.map((k) => t.emotion[k])) : t.discoverFeeling}
          dot={filter.emotions.length ? EMOTION_COLOR[filter.emotions[0]] : undefined}
          selected={filter.emotions.length > 0}
          onPress={() => setSheet('feeling')}
          more
        />
        <Chip
          label={filter.styles.length ? names(filter.styles.map((k) => t.style[k])) : t.styleLabel}
          selected={filter.styles.length > 0}
          onPress={() => setSheet('style')}
          more
        />
        <Chip
          label={filter.occasions.length ? names(filter.occasions.map((k) => t.occasion[k])) : t.occasionLabel}
          selected={filter.occasions.length > 0}
          onPress={() => setSheet('occasion')}
          more
        />
        <Chip label={t.discoverWeather} selected={filter.weather} onPress={byWeather} />
        <Chip label={`${t.discoverSection}: ${filter.fit ? t.fit[filter.fit] : t.discoverEveryone}`} onPress={() => setSheet('fit')} more />
      </ScrollView>
      {note && (
        <Txt v="small" color={C.muted} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
          {note}
        </Txt>
      )}
      <View style={{ height: S.lg }} />
    </View>
  );

  const empty =
    phase === 'loading' ? (
      <View style={styles.empty}>
        <ActivityIndicator color={C.muted} />
        <Txt v="small" color={C.muted}>
          {t.discoverLoading}
        </Txt>
      </View>
    ) : phase === 'error' ? (
      <View style={styles.empty}>
        <Txt v="body" color={C.muted} style={styles.center}>
          {t.discoverError}
        </Txt>
        <Button label={t.discoverRetry} kind="ghost" onPress={() => loadFeed(filter, weather)} />
      </View>
    ) : narrowed && relax.length > 0 ? (
      <View style={styles.empty}>
        <Txt v="lead" style={styles.center}>
          {t.discoverNoMatch}
        </Txt>
        <Txt v="small" color={C.muted} style={styles.center}>
          {t.discoverRelaxHint}
        </Txt>
        {relax.map((r) => (
          <Button key={r.drop} label={fmt(t.discoverRelax[r.drop], { n: r.n })} kind="ghost" onPress={() => change(relaxed(filter, r.drop))} style={{ alignSelf: 'stretch' }} />
        ))}
      </View>
    ) : (
      <View style={styles.empty}>
        <Feather name="compass" size={24} color={C.muted} />
        <Txt v="body" color={C.muted} style={styles.center}>
          {filter.emotions.length || filter.styles.length || filter.occasions.length || filter.weather ? t.discoverNoMatch : t.discoverEmpty}
        </Txt>
        {narrowed && <Button label={t.outfitsClear} kind="ghost" onPress={() => change(startFilter('unisex'))} style={{ alignSelf: 'stretch' }} />}
        <Button label={t.discoverEmptyGo} kind="ghost" onPress={() => router.navigate('/saved')} style={{ alignSelf: 'stretch' }} />
      </View>
    );

  return (
    <Screen scroll={false} contentStyle={{ paddingBottom: 0, paddingHorizontal: 0 }}>
      <FlatList
        ref={listRef}
        data={phase === 'loading' && !refreshing ? [] : list}
        numColumns={2}
        columnWrapperStyle={styles.row}
        keyExtractor={(s) => s.id}
        renderItem={({ item }) => <DiscoverCard share={item} width={cardW} onOpen={open} onLike={onLike} onSave={onSave} />}
        ListHeaderComponent={header}
        ListEmptyComponent={empty}
        ListFooterComponent={paging ? <ActivityIndicator color={C.muted} style={{ marginVertical: S.lg }} /> : undefined}
        contentContainerStyle={{ paddingBottom: 48, paddingHorizontal: S.gutter }}
        showsVerticalScrollIndicator={false}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={C.muted} />}
        onEndReached={next}
        onEndReachedThreshold={0.6}
        initialNumToRender={6}
        windowSize={7}
      />
      <Sheet
        visible={sheet !== null}
        onClose={() => setSheet(null)}
        title={sheet === 'feeling' ? t.discoverFeelingPick : sheet === 'style' ? t.chooseStyle : sheet === 'occasion' ? t.chooseOccasion : t.discoverSection}>
        <View style={styles.choices}>
          {sheet === 'feeling' &&
            EMOTIONS.map((k) => (
              <Chip
                key={k}
                label={t.emotion[k]}
                dot={EMOTION_COLOR[k]}
                selected={filter.emotions.includes(k)}
                onPress={() => change({ ...filter, emotions: toggled(filter.emotions, k) })}
              />
            ))}
          {sheet === 'style' &&
            STYLES.map((k) => (
              <Chip key={k} label={t.style[k]} selected={filter.styles.includes(k)} onPress={() => change({ ...filter, styles: toggled(filter.styles, k) })} />
            ))}
          {sheet === 'occasion' &&
            OCCASIONS.map((k) => (
              <Chip
                key={k}
                label={t.occasion[k]}
                selected={filter.occasions.includes(k)}
                onPress={() => change({ ...filter, occasions: toggled(filter.occasions, k) })}
              />
            ))}
          {sheet === 'fit' &&
            [...FITS, null].map((k) => (
              <Chip
                key={k ?? 'all'}
                label={k ? t.fit[k] : t.discoverEveryone}
                selected={filter.fit === k}
                onPress={() => {
                  change({ ...filter, fit: k });
                  setSheet(null);
                }}
              />
            ))}
        </View>
        {sheet !== 'fit' && <Button label={t.done} onPress={() => setSheet(null)} style={{ marginTop: S.xl }} />}
      </Sheet>
    </Screen>
  );
}

const useStyles = makeStyles(() =>
  StyleSheet.create({
    row: { columnGap: GAP, marginBottom: GAP },
    rail: { marginTop: S.lg, marginHorizontal: -S.gutter, flexGrow: 0 },
    railIn: { gap: 8, paddingHorizontal: S.gutter, paddingVertical: 2 },
    empty: { alignItems: 'center', gap: S.md, paddingVertical: S.xxl },
    center: { textAlign: 'center' },
    choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm },
  }),
);
