import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { usePreventRemove } from 'expo-router';
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { ActivityIndicator, Alert, Animated, PanResponder, Platform, StyleSheet, View, useWindowDimensions } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';

import { WardrobeFull } from '@/components/WardrobeFull';
import { PieceCut } from '@/components/PieceCut';
import { Button, IconButton, Panel, Screen, Txt } from '@/components/ui';
import { useCleansPhotos } from '@/lib/access';
import { cutoutGarment, productGarment, tagGarment } from '@/lib/api';
import { BATCH_MAX, canRetry, dueRows, isWorking, newRow, processRow, type BatchDeps, type BatchLimits, type BatchRow } from '@/lib/batch';
import { CUT_TYPES, GARMENT_SLOTS } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { saveJpeg, savePng, wardrobePhoto } from '@/lib/media';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { newId, useStore } from '@/lib/store';
import { R, S, makeStyles, rimOf, useColors } from '@/lib/theme';

type Exit = 'add' | 'skip';

/**
 * Several picked photos, one card at a time with the same before/after panel as a single photo.
 * Choosing a picture adds the piece and brings the next one; swiping right skips it.
 */
export function BatchAdd({ uris, room }: { uris: string[]; /** how many more pieces the plan holds; null = not known */ room: number | null }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const installId = useStore((s) => s.installId);
  const wardrobeSize = useStore((s) => s.wardrobe.length);
  const addItem = useStore((s) => s.addWardrobeItem);
  const [rows, setRows] = useState<BatchRow[]>(() => uris.slice(0, BATCH_MAX).map((uri, i) => newRow(`p${i}`, uri)));
  const [index, setIndex] = useState(0);
  const [added, setAdded] = useState(0);
  const [skipped, setSkipped] = useState(false); // the previous card was skipped: offer "undo"
  const [left, setLeft] = useState<number | null>(null);
  const [today, setToday] = useState<number | null>(null); // tries left today
  const [exit, setExit] = useState<Exit | null>(null);
  const [leaving, setLeaving] = useState(false);
  const cleans = useCleansPhotos();
  const [limits] = useState<BatchLimits>(() => ({ product: cleans ? null : 'plan' }));
  const jobs = useRef(new Map<string, AbortController>());

  const start = (row: BatchRow) => {
    jobs.current.get(row.key)?.abort();
    const ctrl = new AbortController();
    jobs.current.set(row.key, ctrl);
    const deps: BatchDeps = {
      resize: wardrobePhoto,
      tag: (b64, signal) => tagGarment(b64, locale, installId, false, false, signal),
      product: async (b64, tag, signal, again) => {
        const res = await productGarment(
          { image_b64: b64, type: tag.type, color_hex: tag.color_hex, color_name: tag.color_name, details: tag.details ?? null, again },
          installId,
          signal,
        );
        // answers can arrive out of order: the lowest count is the newest
        setLeft((n) => (n === null ? res.remaining : Math.min(n, res.remaining)));
        if (typeof res.today === 'number') setToday((n) => (n === null ? res.today! : Math.min(n, res.today!)));
        return res.product_image;
      },
      cutout: async (b64, signal) => (await cutoutGarment(b64, installId, signal)).cutout,
    };
    void processRow(row, deps, limits, ctrl.signal, (p) =>
      setRows((all) => all.map((r) => (r.key === row.key ? { ...r, ...p } : r))),
    );
  };

  useEffect(() => {
    dueRows(rows, index, new Set(jobs.current.keys())).forEach(start);
    // the next photos start when a new card comes up, not on every step of a photo
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [index]);

  useEffect(() => {
    const running = jobs.current;
    return () => running.forEach((c) => c.abort());
  }, []);

  const restart = (row: BatchRow, again = false) => {
    const fresh: BatchRow = { ...row, again, stage: 'wait', error: null, note: null };
    setRows((all) => all.map((r) => (r.key === row.key ? fresh : r)));
    start(fresh);
  };

  const full = room !== null && added >= room && index < rows.length; // no room for the rest
  const row = full ? undefined : (rows[index] as BatchRow | undefined);

  usePreventRemove(!leaving && !!row, ({ repeat }) => {
    const go = () => {
      setLeaving(true);
      repeat();
    };
    const text = fmt(t.batchLeave, { n: rows.length - index });
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(text)) go();
    } else {
      Alert.alert(t.batchLeaveTitle, text, [
        { text: t.cancel, style: 'cancel' },
        { text: t.batchLeaveOk, style: 'destructive', onPress: go },
      ]);
    }
  });

  const addPiece = (cutout: string | null) => {
    if (!row?.photo || !row.tag || exit) return;
    jobs.current.get(row.key)?.abort(); // the original was chosen before the product shot was ready
    const id = newId();
    const { type, name, color_hex, color_name, warmth, cut } = row.tag;
    const finalName = name.trim() || t.garment[type] || type;
    addItem({
      id,
      slot: GARMENT_SLOTS[type] ?? 'top',
      type,
      name: finalName,
      color_hex,
      color_name: color_name || finalName,
      warmth,
      ...(cut ? { cut } : {}),
      photoUri: saveJpeg('wardrobe', id, row.photo.base64),
      ...(cutout ? { cutoutUri: savePng('wardrobe', id, cutout) } : {}),
      // the original was chosen: the cleaned picture is kept for going back without waiting
      ...(!cutout && row.made ? { cleanUri: savePng('wardrobe', id, row.made) } : {}),
      createdAt: Date.now(),
    });
    track('wardrobe_add');
    setAdded((n) => n + 1);
    setExit('add');
  };

  // The card has left the screen: bring the next one.
  const gone = (how: Exit) => {
    if (how === 'skip' && row) jobs.current.get(row.key)?.abort();
    setSkipped(how === 'skip');
    setExit(null);
    setIndex((i) => i + 1);
  };

  const undo = () => {
    const back = rows[index - 1];
    setSkipped(false);
    setIndex(index - 1);
    if (back && isWorking(back)) restart(back); // it was stopped half-way when skipped
  };

  const busy = !!row && isWorking(row);
  const error =
    row?.stage !== 'error' ? null
      : row.error === 'not_garment' ? t.batchNotGarment
        : row.error === 'network' ? t.batchNetwork
          : row.error === 'quota' ? t.batchTagLimit
            : row.error === 'full' ? t.wardrobeFull : t.batchFailed;
  const note = !row || busy ? null
    : row.note === 'day' ? (row.madeKind === 'bg' ? t.batchDay : t.productDailyPlain)
      : row.note === 'month' ? (row.madeKind === 'bg' ? t.batchMonth : t.productLimitPlain)
        : row.note === 'failed' ? (row.madeKind === 'bg' ? t.productFailed : t.productFailedPlain) : null;
  // the product shot failed: another try is the best next step, the plain cut-out only a second choice
  const retryFirst = !!row && row.note === 'failed' && row.madeKind !== 'product' && canRetry(row);
  const useMade = row?.made ? (
    <Button
      label={retryFirst ? t.batchUseClean : t.productUse}
      icon="check"
      kind={retryFirst ? 'ghost' : 'primary'}
      onPress={() => addPiece(row.made)}
      testID="product-use"
    />
  ) : null;
  const undoRow = skipped && (
    <View style={styles.undo} accessibilityLiveRegion="polite">
      <Txt v="small" color={C.muted}>
        {t.batchSkipped}
      </Txt>
      <Button small kind="ghost" icon="corner-up-left" label={t.batchUndo} onPress={undo} style={styles.touch} testID="batch-undo" />
    </View>
  );

  return (
    <Screen edges={['top', 'bottom']} contentStyle={{ overflow: 'hidden' }}>
      <View style={styles.header}>
        <Txt v="h2" accessibilityRole="header" style={{ flex: 1 }}>
          {t.addPiece}
        </Txt>
        {row && (
          <Txt v="body" color={C.muted} testID="batch-progress">
            {index + 1} / {rows.length}
          </Txt>
        )}
        <IconButton icon="x" label={t.close} onPress={() => goBack('/wardrobe')} />
      </View>

      {!row ? (
        <View style={{ marginTop: S.xl, gap: S.md }} testID="batch-finished">
          <Txt v="h1">{added ? fmt(t.batchFinished, { n: added }) : t.batchFinishedNone}</Txt>
          {full && <WardrobeFull limit={wardrobeSize} />}
          {added > 0 && !full && (
            <Txt v="body" color={C.textDim}>
              {t.batchFinishedHint}
            </Txt>
          )}
          <Button label={t.batchBack} kind={full ? 'ghost' : 'primary'} onPress={() => goBack('/wardrobe')} style={{ marginTop: full ? 0 : S.md }} testID="batch-back" />
          {undoRow}
        </View>
      ) : (
        <>
          <SwipeCard key={row.key} exit={exit} onSkip={() => !exit && setExit('skip')} onGone={gone} label={t.batchSkipping}>
            <Panel style={{ gap: S.md }}>
              {row.made && !busy ? (
                <View style={styles.compare} testID="product-compare">
                  {([[t.productBefore, row.photo?.uri, false], [t.productAfter, row.made, true]] as const).map(([label, uri, after]) => (
                    <View key={label} style={{ flex: 1, gap: 6 }}>
                      <Txt v="label" color={C.muted}>
                        {label}
                      </Txt>
                      <View style={[styles.tile, after && row.madeKind === 'product' && styles.after]}>
                        <Image source={{ uri }} style={StyleSheet.absoluteFill} contentFit="contain" />
                      </View>
                    </View>
                  ))}
                </View>
              ) : (
                <View style={[styles.tile, styles.single]}>
                  {/* the picked file itself is never shown: at full size it can use up the phone's memory */}
                  {row.photo && <Image source={{ uri: row.photo.uri }} style={StyleSheet.absoluteFill} contentFit="contain" />}
                  {busy && (
                    <View style={styles.busy} accessibilityLiveRegion="polite">
                      <ActivityIndicator color={C.nightInk} />
                      <Txt v="smallSemi" color={C.nightInk}>
                        {row.stage === 'product' ? t.productWorking : row.stage === 'bg' ? t.cutoutWorking : t.analyzing}
                      </Txt>
                    </View>
                  )}
                </View>
              )}

              {row.tag && !error && (
                <View style={{ gap: 2 }}>
                  <Txt v="bodySemi" numberOfLines={1} testID="batch-name">
                    {row.tag.name}
                  </Txt>
                  <View style={styles.meta}>
                    <View style={[styles.dot, { backgroundColor: row.tag.color_hex }, rimOf(C, row.tag.color_hex)]} />
                    <Txt v="tiny" color={C.muted} style={{ flex: 1 }}>
                      {[t.garment[row.tag.type], row.tag.color_name, row.tag.needs_review ? t.batchReview : null].filter(Boolean).join(' · ')}
                    </Txt>
                  </View>
                </View>
              )}
              {row.tag && !error && CUT_TYPES.has(row.tag.type) && (
                <PieceCut
                  type={row.tag.type}
                  value={row.tag.cut ?? null}
                  onChange={(cut) => setRows((all) => all.map((r) => (r.key === row.key && r.tag ? { ...r, tag: { ...r.tag, cut } } : r)))}
                />
              )}
              {note && (
                <View style={styles.note}>
                  <Feather name="info" size={20} color={C.text} />
                  <Txt v="small" color={C.text} style={{ flex: 1 }} accessibilityLiveRegion="polite" testID="batch-note">
                    {note}
                  </Txt>
                </View>
              )}
              {error && (
                <Txt v="small" color={C.danger} accessibilityLiveRegion="polite" testID="batch-error">
                  {error}
                </Txt>
              )}
              {left !== null && row.madeKind === 'product' && !busy && (
                <Txt v="tiny" color={C.muted}>
                  {[fmt(t.productLeft, { n: left }), today !== null && today <= 10 ? fmt(t.productToday, { n: today }) : null].filter(Boolean).join(' · ')}
                </Txt>
              )}

              {row.made && !busy && !retryFirst && useMade}
              {canRetry(row) && (
                <Button label={t.productRetry} icon="refresh-cw" kind={retryFirst ? 'primary' : 'ghost'} onPress={() => restart(row, row.madeKind === 'product' && !row.note)} testID="product-retry" />
              )}
              {row.made && !busy && retryFirst && useMade}
              {row.tag && row.photo && !error && (
                <Button
                  label={row.note === 'plan' ? t.saveToWardrobe : t.productOriginal}
                  icon={row.note === 'plan' ? 'plus' : 'image'}
                  kind={row.made || busy || retryFirst ? 'ghost' : 'primary'}
                  onPress={() => addPiece(null)}
                  testID="product-original"
                />
              )}
            </Panel>
          </SwipeCard>

          <View style={styles.skip}>
            <Txt v="small" color={C.muted} style={{ flex: 1 }}>
              {t.batchSkipHint}
            </Txt>
            <Button small kind="ghost" icon="arrow-right" label={t.batchSkip} onPress={() => !exit && setExit('skip')} style={styles.touch} testID="batch-skip" />
          </View>
          {undoRow}
          {uris.length > BATCH_MAX && index === 0 && (
            <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
              {fmt(t.batchTooMany, { n: BATCH_MAX })}
            </Txt>
          )}
        </>
      )}
    </Screen>
  );
}

/** A card that follows the finger to the right. Past a third of the screen (or a quick flick) it flies off: skip. */
function SwipeCard({ exit, onSkip, onGone, label, children }: {
  /** set by the parent: 'skip' flies off to the right, 'add' lifts away; then onGone is called */
  exit: Exit | null;
  onSkip: () => void;
  onGone: (how: Exit) => void;
  label: string;
  children: ReactNode;
}) {
  const C = useColors();
  const styles = useStyles();
  const { width } = useWindowDimensions();
  const still = useReducedMotion();
  const [x] = useState(() => new Animated.Value(0));
  const [enter] = useState(() => new Animated.Value(still ? 1 : 0));
  const native = Platform.OS !== 'web';

  useEffect(() => {
    Animated.timing(enter, { toValue: 1, duration: still ? 0 : 240, useNativeDriver: native }).start();
  }, [enter, still, native]);

  useEffect(() => {
    if (!exit) return;
    const anim =
      exit === 'skip'
        ? Animated.timing(x, { toValue: width * 1.2, duration: still ? 0 : 220, useNativeDriver: native })
        : Animated.timing(enter, { toValue: 0, duration: still ? 0 : 180, useNativeDriver: native });
    anim.start(({ finished }) => finished && onGone(exit));
    // runs once per exit; onGone only moves on to the next card
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [exit]);

  const pan = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_, g) => !exit && g.dx > 10 && g.dx > Math.abs(g.dy) * 1.5,
        onPanResponderMove: (_, g) => x.setValue(Math.max(0, g.dx)),
        onPanResponderTerminationRequest: () => false,
        onPanResponderRelease: (_, g) => {
          if (g.dx > width * 0.33 || (g.dx > 40 && g.vx > 0.6)) onSkip();
          else Animated.spring(x, { toValue: 0, bounciness: 4, useNativeDriver: native }).start();
        },
        onPanResponderTerminate: () => Animated.spring(x, { toValue: 0, useNativeDriver: native }).start(),
      }),
    [exit, onSkip, width, x, native],
  );

  return (
    <Animated.View
      {...pan.panHandlers}
      testID="batch-card"
      style={[
        styles.card,
        {
          opacity: enter,
          transform: [
            { translateX: x },
            { rotate: x.interpolate({ inputRange: [0, width], outputRange: ['0deg', '9deg'] }) },
            { scale: enter.interpolate({ inputRange: [0, 1], outputRange: [0.95, 1] }) },
          ],
        },
      ]}>
      {children}
      <Animated.View
        pointerEvents="none"
        style={[styles.badge, { opacity: x.interpolate({ inputRange: [0, 30, width * 0.33], outputRange: [0, 0.2, 1], extrapolate: 'clamp' }) }]}>
        <Feather name="arrow-right" size={16} color={C.nightInk} />
        <Txt v="smallSemi" color={C.nightInk}>
          {label}
        </Txt>
      </Animated.View>
    </Animated.View>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.sm },
  // web: horizontal moves belong to the card, vertical ones scroll the page
  card: { marginTop: S.lg, ...(Platform.OS === 'web' ? ({ touchAction: 'pan-y', userSelect: 'none' } as object) : null) },
  compare: { flexDirection: 'row', gap: S.md },
  tile: { aspectRatio: 0.8, borderRadius: R.board - 6, overflow: 'hidden', backgroundColor: C.board },
  single: { width: '72%', alignSelf: 'center' },
  after: { backgroundColor: '#FFFFFF' },
  busy: { ...StyleSheet.absoluteFill, backgroundColor: C.nightTop + 'C7', alignItems: 'center', justifyContent: 'center', gap: 10, padding: S.md },
  meta: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  note: { flexDirection: 'row', alignItems: 'flex-start', gap: S.sm },
  dot: { width: 10, height: 10, borderRadius: 5 },
  badge: {
    position: 'absolute', top: S.lg, left: S.lg, flexDirection: 'row', alignItems: 'center', gap: 6,
    paddingHorizontal: 14, minHeight: 36, borderRadius: R.pill, backgroundColor: C.nightTop + 'E6',
  },
  skip: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.lg },
  touch: { minHeight: 44 },
  undo: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.md, marginTop: S.sm },
}));
