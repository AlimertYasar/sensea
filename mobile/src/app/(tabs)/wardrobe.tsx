import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useMemo } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { BrandBar } from '@/components/BrandBar';
import { Garment } from '@/components/garments';
import { Button, Panel, Screen, Txt } from '@/components/ui';
import { fmt, useT } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import { canTryOn, togglePick, tryonPhoto } from '@/lib/tryon';
import type { Entry, Slot, WardrobeItem } from '@/lib/types';
import { wardrobeReady } from '@/lib/useGenerate';
import { FAMILY_SWATCH } from '@/lib/prefs';
import { type WardrobeAnalysis, analyzeWardrobe, daysSince, forgotten, wearStats } from '@/lib/wear';

const ORDER: Slot[] = ['top', 'outer', 'bottom', 'one_piece', 'shoes', 'accessory'];

function Locked() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const demo: [string, string, number][] = [
    ['knit', '#C9B79C', -6],
    ['jeans', '#3B5B8C', 4],
    ['sneakers', '#F4F4F4', -3],
    ['coat', '#4A4560', 6],
  ];
  return (
    <Screen>
      <BrandBar />
      <Txt v="h1" style={{ marginTop: S.xs }} accessibilityRole="header">
        {t.lockedTitle}
      </Txt>
      <View style={styles.lockedBoard}>
        {demo.map(([g, c, r]) => (
          <View key={g} style={{ transform: [{ rotate: `${r}deg` }] }}>
            <Garment type={g} color={c} size={78} />
          </View>
        ))}
      </View>
      <Txt v="body" color={C.textDim}>
        {t.lockedBody}
      </Txt>
      <Button
        label={t.upgradePlus}
        onPress={() => router.push({ pathname: '/paywall', params: { focus: 'plus' } })}
        style={{ marginTop: S.xl }}
      />
    </Screen>
  );
}

function Analysis({ a }: { a: WardrobeAnalysis }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const total = a.colours.reduce((x, c) => x + c.n, 0) || 1;
  return (
    <View style={styles.analysis}>
      <Txt v="h3">{t.analysisTitle}</Txt>
      <Txt v="smallSemi" color={C.textDim} style={{ marginTop: S.md }}>
        {t.analysisColours}
      </Txt>
      <View style={styles.colourBar}>
        {a.colours.map((c) => (
          <View key={c.family} style={{ flex: c.n, backgroundColor: FAMILY_SWATCH[c.family] }} />
        ))}
      </View>
      <View style={styles.legend}>
        {a.colours.slice(0, 6).map((c) => (
          <View key={c.family} style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: FAMILY_SWATCH[c.family] }]} />
            <Txt v="tiny" color={C.textDim}>
              {t.colorNames[c.family]} {Math.round((c.n / total) * 100)}%
            </Txt>
          </View>
        ))}
      </View>
      <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }}>
        {fmt(t.analysisNeutral, { n: Math.round(a.neutralShare * 100) })}
        {a.unused > 0 && !a.tips.includes('unused') ? ' ' + fmt(t.analysisUnused, { n: a.unused }) : ''}
      </Txt>
      <View style={{ marginTop: S.md, gap: S.sm }}>
        {(a.tips.length ? a.tips : ['good']).map((k) => (
          <View key={k} style={styles.tip}>
            <Feather name={k === 'good' ? 'check' : 'arrow-right'} size={14} color={C.text} style={{ marginTop: 3 }} />
            <Txt v="body" style={{ flex: 1 }}>
              {k === 'good' ? t.analysisGood : t.analysisTips[k]}
            </Txt>
          </View>
        ))}
      </View>
      <Pressable accessibilityRole="button" onPress={() => router.push('/capsule')} style={styles.capsuleLink} hitSlop={6}>
        <Txt v="bodySemi" style={{ flex: 1 }}>
          {t.capsuleLink}
        </Txt>
        <Feather name="chevron-right" size={18} color={C.textDim} />
      </Pressable>
    </View>
  );
}

/** "Try on a model": the last try-on's photo, or two of the user's own pieces, beside the invitation. */
function TryonCard({ items, entries }: { items: WardrobeItem[]; entries: Entry[] }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const last = useMemo(() => entries.find((e) => e.tryon && e.renders?.[0])?.renders?.[0], [entries]);
  const sample = useMemo(
    () =>
      (['bottom', 'top', 'shoes', 'outer', 'one_piece', 'accessory'] as Slot[])
        .flatMap((s) => items.find((w) => w.slot === s && tryonPhoto(w)) ?? [])
        .slice(0, 2)
        .reduce<WardrobeItem[]>(togglePick, []),
    [items],
  );
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${t.tryonTitle}. ${t.tryonHint}`}
      onPress={() => router.push('/wardrobe/try')}
      style={({ pressed }) => [{ marginTop: S.lg }, pressed && { opacity: 0.85 }]}>
      <Panel padded={false} style={styles.tryon}>
        <View style={styles.tryonText}>
          <View>
            <Txt v="h2">{t.tryonTitle}</Txt>
            <Txt v="small" color={C.muted} style={{ marginTop: S.xs }}>
              {t.tryonHint}
            </Txt>
          </View>
          <View style={styles.tryonGo}>
            <Txt v="smallSemi">{t.tryonPick}</Txt>
            <Feather name="chevron-right" size={16} color={C.ink} />
          </View>
        </View>
        <View style={styles.tryonPic}>
          {last ? (
            <Image source={{ uri: last }} style={StyleSheet.absoluteFill} contentFit="cover" contentPosition="top" />
          ) : (
            sample.map((it) => (
              <Image key={it.id} source={{ uri: it.cutoutUri ?? tryonPhoto(it) }} style={styles.tryonPiece} contentFit="contain" />
            ))
          )}
        </View>
      </Panel>
    </Pressable>
  );
}

export default function Wardrobe() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const tier = useStore((s) => s.tier);
  const items = useStore((s) => s.wardrobe);
  const entries = useStore((s) => s.entries);
  const stats = useMemo(() => wearStats(entries), [entries]);
  const comeback = useMemo(() => forgotten(items, stats).slice(0, 8), [items, stats]);
  const analysis = useMemo(() => analyzeWardrobe(items, stats), [items, stats]);

  if (tier !== 'plus') return <Locked />;

  const buildWith = (id: string) => router.navigate({ pathname: '/', params: { anchor: id } });

  const groups = ORDER.map((slot) => ({ slot, items: items.filter((i) => i.slot === slot) })).filter((g) => g.items.length);

  return (
    <Screen>
      <BrandBar />
      <View style={styles.head}>
        <View style={{ flex: 1 }}>
          <Txt v="h1" accessibilityRole="header">
            {t.wardrobeTitle}
          </Txt>
          <Txt v="small" color={C.textDim}>
            {items.length ? fmt(t.pieces_n, { n: items.length }) : t.wardrobeHint}
          </Txt>
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t.addPiece}
          onPress={() => router.push('/wardrobe/add')}
          style={({ pressed }) => [styles.add, pressed && { opacity: 0.8 }]}>
          <Feather name="plus" size={22} color={C.onBrand} />
        </Pressable>
      </View>

      {canTryOn(items) && <TryonCard items={items} entries={entries} />}

      {wardrobeReady(items) && <Analysis a={analysis} />}

      {items.length === 0 || !wardrobeReady(items) ? (
        <View style={styles.empty}>
          <Feather name="camera" size={22} color={C.textFaint} />
          <Txt v="body" color={C.textDim} style={{ textAlign: 'center' }}>
            {t.wardrobeEmpty}
          </Txt>
          {items.length === 0 && (
            <Button label={t.addPiece} icon="plus" onPress={() => router.push('/wardrobe/add')} style={{ alignSelf: 'stretch' }} />
          )}
        </View>
      ) : null}

      {comeback.length > 0 && wardrobeReady(items) && (
        <View style={{ marginTop: S.xl }}>
          <Txt v="h3">{t.forgottenTitle}</Txt>
          <Txt v="small" color={C.textDim} style={{ marginBottom: S.md }}>
            {t.forgottenHint}
          </Txt>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
            {comeback.map((it) => {
              const d = daysSince(stats[it.id]?.lastWornAt ?? null);
              return (
                <Pressable
                  key={it.id}
                  accessibilityRole="button"
                  accessibilityLabel={`${t.outfitWithThis}: ${it.name}`}
                  onPress={() => buildWith(it.id)}
                  style={({ pressed }) => [styles.mini, pressed && { opacity: 0.85 }]}>
                  <Image source={{ uri: it.cutoutUri ?? it.photoUri }} style={styles.miniPhoto} contentFit={it.cutoutUri ? 'contain' : 'cover'} />
                  <Txt v="tiny" numberOfLines={1}>
                    {it.name}
                  </Txt>
                  <Txt v="tiny" color={C.textFaint}>
                    {d === null ? t.neverWorn : fmt(t.lastWornDays, { n: d })}
                  </Txt>
                </Pressable>
              );
            })}
          </ScrollView>
        </View>
      )}

      {groups.map((g) => (
        <View key={g.slot} style={{ marginTop: S.xl }}>
          <Txt v="h3" style={{ marginBottom: S.md }}>
            {t.slot[g.slot]}
          </Txt>
          <View style={styles.grid}>
            {g.items.map((it) => (
              <Pressable
                key={it.id}
                accessibilityRole="button"
                accessibilityLabel={it.name}
                onPress={() => router.push({ pathname: '/wardrobe/add', params: { id: it.id } })}
                style={({ pressed }) => [styles.tile, pressed && { opacity: 0.85 }]}>
                <Image
                  source={{ uri: it.cutoutUri ?? it.photoUri }}
                  style={[styles.photo, it.cutoutUri && { padding: 6 }]}
                  contentFit={it.cutoutUri ? 'contain' : 'cover'}
                />
                <View style={styles.tileFoot}>
                  <View style={[styles.dot, { backgroundColor: it.color_hex }]} />
                  <Txt v="tiny" numberOfLines={1} style={{ flex: 1 }}>
                    {it.name}
                  </Txt>
                </View>
                <Txt v="tiny" color={C.textFaint} style={styles.wear} numberOfLines={1}>
                  {stats[it.id]?.count ? fmt(t.wornTimes, { n: stats[it.id].count }) : t.neverWorn}
                </Txt>
              </Pressable>
            ))}
          </View>
        </View>
      ))}
    </Screen>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  analysis: { marginTop: S.lg, padding: S.lg, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface },
  colourBar: { flexDirection: 'row', height: 12, borderRadius: 4, overflow: 'hidden', marginTop: S.sm, gap: 2 },
  legend: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: S.sm },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  legendDot: { width: 10, height: 10, borderRadius: 5, borderWidth: StyleSheet.hairlineWidth, borderColor: C.line },
  tip: { flexDirection: 'row', gap: S.sm },
  capsuleLink: { flexDirection: 'row', alignItems: 'center', marginTop: S.lg, paddingTop: S.md, borderTopWidth: 1, borderTopColor: C.line },
  head: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.xs },
  add: { width: 52, height: 52, borderRadius: 26, backgroundColor: C.brand, alignItems: 'center', justifyContent: 'center' },
  toggle: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: S.lg,
    padding: S.lg,
    borderRadius: R.card,
    backgroundColor: C.surface,
  },
  tryon: { flexDirection: 'row', minHeight: 156, overflow: 'hidden' },
  tryonText: { flex: 1, padding: S.lg, justifyContent: 'space-between', gap: S.md },
  tryonGo: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  tryonPic: { width: 124, backgroundColor: C.board, alignItems: 'center', justifyContent: 'center', gap: 4, paddingVertical: 10 },
  tryonPiece: { flex: 1, width: 100 },
  empty: { alignItems: 'center', gap: S.md, paddingVertical: S.xl },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  tile: { width: '31.5%', borderRadius: 16, overflow: 'hidden', backgroundColor: C.surface },
  photo: { width: '100%', aspectRatio: 0.85, backgroundColor: C.board },
  tileFoot: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 8, paddingTop: 8 },
  wear: { paddingHorizontal: 8, paddingBottom: 8, paddingTop: 2 },
  mini: { width: 104, gap: 4 },
  miniPhoto: { width: 104, height: 120, borderRadius: 14, backgroundColor: C.board },
  dot: { width: 10, height: 10, borderRadius: 5, borderWidth: 1, borderColor: '#FFFFFF33' },
  lockedBoard: {
    marginVertical: S.xl,
    height: 150,
    borderRadius: R.board,
    backgroundColor: C.board,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
  },
}));
