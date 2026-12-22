import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { router, useLocalSearchParams, usePreventRemove } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Alert, Animated, Easing, Platform, Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ReportLink, ReportSheet } from '@/components/ReportSheet';
import { Check, confirmDelete } from '@/components/Selection';
import { Button, Chip, IconButton, Screen, TopBar, Txt } from '@/components/ui';
import { ApiError, getMe, tryOnPieces } from '@/lib/api';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { saveJpeg, wardrobePhoto } from '@/lib/media';
import { reportError, track } from '@/lib/monitoring';
import { newId, useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import { TRYON_MAX, TRYON_MIN, TRYON_SLOTS, togglePick, tryonEntry, tryonPhoto } from '@/lib/tryon';
import type { Entry, Slot, TryonVerdict, WardrobeItem } from '@/lib/types';

const shown = (w: WardrobeItem) => w.cutoutUri ?? tryonPhoto(w);

function PiecePic({ item, style }: { item?: WardrobeItem; style: object }) {
  const C = useColors();
  return (
    <View style={[{ backgroundColor: C.board, borderRadius: 16, overflow: 'hidden' }, style]}>
      {item && <Image source={{ uri: shown(item) }} style={{ flex: 1, margin: item.cutoutUri ? 6 : 0 }} contentFit={item.cutoutUri ? 'contain' : 'cover'} />}
    </View>
  );
}

/** "Try on a model": pick 2-4 wardrobe pieces, wait while a model is drawn wearing them, see how faithful each came out. */
export default function TryOn() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  const wardrobe = useStore((s) => s.wardrobe);
  const saved = useStore((s) => (id ? s.entries.find((e) => e.id === id && e.tryon) : undefined));
  const installId = useStore((s) => s.installId);
  const fit = useStore((s) => s.profile.fit);
  const tier = useStore((s) => s.tier);
  const locale = useLocale();
  const t = useT();
  const usable = useMemo(() => wardrobe.filter(tryonPhoto), [wardrobe]);
  const piecesOf = (e: Entry) => e.rec.outfits[0].items.flatMap((i) => usable.find((w) => w.id === i.wardrobe_id) ?? []);

  const [stage, setStage] = useState<'pick' | 'wait' | 'result'>(saved ? 'result' : 'pick');
  const [picked, setPicked] = useState<WardrobeItem[]>(() => (saved ? piecesOf(saved) : []));
  const [slot, setSlot] = useState<Slot | null>(null);
  const [result, setResult] = useState<Entry | null>(saved ?? null);
  const [previous, setPrevious] = useState<Entry | null>(null);
  const [left, setLeft] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [leaving, setLeaving] = useState(false);
  const run = useRef<AbortController | null>(null);

  const isSaved = useStore((s) => !!result && s.entries.some((e) => e.id === result.id));

  useEffect(() => {
    track('tryon_view');
    getMe(installId)
      .then((me) => setLeft(me.tryons_left ?? null))
      .catch(() => {});
    return () => run.current?.abort();
  }, [installId]);

  const cancel = () => {
    run.current?.abort();
    run.current = null;
    setStage(result ? 'result' : 'pick');
  };

  // closing the page while waiting goes back to the pieces; an image that isn't saved asks first
  usePreventRemove(!leaving && (stage === 'wait' || (stage === 'result' && !!result && !isSaved)), ({ repeat }) => {
    if (stage === 'wait') return cancel();
    const go = () => {
      setLeaving(true);
      repeat();
    };
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(t.tryonLeave)) go();
      return;
    }
    Alert.alert(t.tryonLeaveTitle, t.tryonLeave, [
      { text: t.cancel, style: 'cancel' },
      { text: t.tryonLeaveOk, style: 'destructive', onPress: go },
    ]);
  });

  const dress = async (pieces: WardrobeItem[]) => {
    if (pieces.length < TRYON_MIN) return setStage('pick');
    if (tier !== 'plus') return router.push({ pathname: '/paywall', params: { focus: 'plus' } });
    const mine = new AbortController();
    run.current = mine;
    setMessage(null);
    setPicked(pieces);
    setStage('wait');
    try {
      const photos = await Promise.all(pieces.map((w) => wardrobePhoto(tryonPhoto(w))));
      if (mine.signal.aborted) return;
      const r = await tryOnPieces(
        {
          pieces: pieces.map((w, i) => ({ id: w.id, slot: w.slot, type: w.type, color_hex: w.color_hex, image_b64: photos[i].base64 })),
          fit,
          locale,
        },
        installId,
        mine.signal,
      );
      if (run.current !== mine) return; // cancelled meanwhile
      setLeft(r.remaining);
      setPrevious(result);
      setResult(tryonEntry(newId(), Date.now(), pieces, r.pieces, r.image));
      setStage('result');
    } catch (e) {
      if (run.current !== mine) return;
      const code = e instanceof ApiError ? e.code : 'server';
      setStage(result ? 'result' : 'pick');
      if (code === 'plus' || code === 'premium') return router.push({ pathname: '/paywall', params: { focus: 'plus' } });
      if (code === 'quota') setLeft(0);
      setMessage(
        code === 'quota' ? t.tryonNone : code === 'tryon_daily' ? t.tryonDaily : code === 'network' ? t.errNetwork : code === 'rate' ? t.errRate : t.tryonFailed,
      );
      if (!(e instanceof ApiError)) reportError(e);
    }
  };

  const save = () => {
    if (!result) return;
    const image = result.renders?.[0];
    const kept = image?.startsWith('data:') ? { ...result, renders: { 0: saveJpeg('renders', `${result.id}-0`, image) } } : result;
    useStore.getState().addEntry(kept);
    setResult(kept);
    track('tryon_saved');
  };

  const close = () => (router.canGoBack() ? router.back() : router.replace('/wardrobe'));

  if (stage === 'wait') return <Waiting pieces={picked} onCancel={cancel} />;
  if (stage === 'result' && result)
    return (
      <Result
        entry={result}
        wardrobe={wardrobe}
        saved={isSaved}
        message={message}
        onBack={close}
        onSave={save}
        onAgain={() => dress(piecesOf(result))}
        onPrevious={
          previous && previous.id !== result.id
            ? () => {
                setResult(previous);
                setPrevious(result);
                setPicked(piecesOf(previous));
              }
            : undefined
        }
        onChange={(s) => {
          setPicked(piecesOf(result));
          setSlot(s);
          setMessage(null);
          setStage('pick');
        }}
        onDelete={() =>
          confirmDelete([result.id], t, () => {
            setLeaving(true);
            close();
          })
        }
      />
    );
  return (
    <Pick
      items={usable}
      picked={picked}
      slot={slot}
      left={left}
      message={message}
      onSlot={setSlot}
      onToggle={(w) => {
        const next = togglePick(picked, w);
        setMessage(next === picked ? t.tryonFull : null);
        setPicked(next);
      }}
      onClose={() => (result ? setStage('result') : close())}
      onGo={() => dress(picked)}
    />
  );
}

function Pick({
  items,
  picked,
  slot,
  left,
  message,
  onSlot,
  onToggle,
  onClose,
  onGo,
}: {
  items: WardrobeItem[];
  picked: WardrobeItem[];
  slot: Slot | null;
  left: number | null;
  message: string | null;
  onSlot: (s: Slot | null) => void;
  onToggle: (w: WardrobeItem) => void;
  onClose: () => void;
  onGo: () => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const slots = TRYON_SLOTS.filter((s) => items.some((w) => w.slot === s));
  const list = slots.flatMap((s) => (slot && slot !== s ? [] : items.filter((w) => w.slot === s)));
  const status = message ?? (left === 0 ? t.tryonNone : picked.length < TRYON_MIN || left === null ? t.tryonRule : fmt(t.tryonLeft, { n: left }));

  const footer = (
    <View style={{ gap: S.md }}>
      <View style={styles.tray}>
        {picked.map((w) => (
          <Pressable key={w.id} accessibilityRole="button" accessibilityLabel={`${t.delete}: ${w.name}`} onPress={() => onToggle(w)}>
            <PiecePic item={w} style={styles.trayPiece} />
          </Pressable>
        ))}
        {picked.length < TRYON_MAX && (
          <View style={[styles.trayPiece, styles.trayEmpty]}>
            <Feather name="plus" size={16} color={C.muted} />
          </View>
        )}
        <Txt v="tiny" color={C.muted} style={{ flex: 1 }} accessibilityLiveRegion="polite">
          {status}
        </Txt>
      </View>
      <Button label={t.tryonDress} onPress={onGo} disabled={picked.length < TRYON_MIN || left === 0} />
    </View>
  );

  return (
    <Screen edges={['top', 'bottom']} footer={footer}>
      <TopBar
        title={t.tryonPick}
        backIcon="x"
        onBack={onClose}
        right={
          <Txt v="small" color={C.muted}>
            {picked.length} / {TRYON_MAX}
          </Txt>
        }
      />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.rail} contentContainerStyle={styles.railIn}>
        <Chip label={t.tryonAll} selected={!slot} onPress={() => onSlot(null)} />
        {slots.map((s) => (
          <Chip key={s} label={t.slot[s]} selected={slot === s} onPress={() => onSlot(s)} />
        ))}
      </ScrollView>
      <View style={styles.grid}>
        {list.map((w) => {
          const on = picked.some((p) => p.id === w.id);
          return (
            <Pressable
              key={w.id}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: on }}
              aria-checked={on}
              accessibilityLabel={w.name}
              onPress={() => onToggle(w)}
              style={({ pressed }) => [styles.tile, pressed && { opacity: 0.85 }]}>
              <PiecePic item={w} style={{ ...styles.tilePic, borderColor: on ? C.accent : 'transparent' }} />
              {on && (
                <View style={styles.tick}>
                  <Check on />
                </View>
              )}
              <Txt v="tiny" numberOfLines={1} style={{ marginTop: 6 }}>
                {w.name}
              </Txt>
            </Pressable>
          );
        })}
      </View>
    </Screen>
  );
}

function Waiting({ pieces, onCancel }: { pieces: WardrobeItem[]; onCancel: () => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [bar] = useState(() => new Animated.Value(0));
  const [long, setLong] = useState(false);
  useEffect(() => {
    // fills most of the way in the usual 45 s, then creeps: it never claims to be finished
    const anim = Animated.sequence([
      Animated.timing(bar, { toValue: 0.88, duration: 45000, easing: Easing.out(Easing.quad), useNativeDriver: false }),
      Animated.timing(bar, { toValue: 0.98, duration: 60000, easing: Easing.linear, useNativeDriver: false }),
    ]);
    anim.start();
    const late = setTimeout(() => setLong(true), 50000);
    return () => {
      anim.stop();
      clearTimeout(late);
    };
  }, [bar]);
  return (
    <Screen
      scroll={false}
      edges={['top', 'bottom']}
      footer={
        <View style={{ gap: S.sm }}>
          <Txt v="tiny" color={C.muted} style={{ textAlign: 'center' }}>
            {t.tryonWaitCancel}
          </Txt>
          <Button kind="ghost" label={t.cancel} onPress={onCancel} />
        </View>
      }>
      <View style={styles.wait}>
        <View style={styles.waitRow}>
          {pieces.map((w) => (
            <View key={w.id} style={{ flex: 1, maxWidth: 132 }}>
              <PiecePic item={w} style={{ width: '100%', aspectRatio: 0.8 }} />
              <Txt v="tiny" color={C.muted} numberOfLines={2} style={{ marginTop: S.sm }}>
                {w.name}
              </Txt>
            </View>
          ))}
        </View>
        <View>
          <Txt v="h1" accessibilityRole="header">
            {t.tryonWait}
          </Txt>
          <Txt v="body" color={C.muted} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
            {long ? t.tryonWaitLong : t.tryonWaitBody}
          </Txt>
          <View style={styles.bar} accessibilityRole="progressbar" accessibilityLabel={t.tryonWait}>
            <Animated.View
              style={{ height: 2, backgroundColor: C.ink, width: bar.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }}
            />
          </View>
        </View>
      </View>
    </Screen>
  );
}

function Result({
  entry,
  wardrobe,
  saved,
  message,
  onBack,
  onSave,
  onAgain,
  onPrevious,
  onChange,
  onDelete,
}: {
  entry: Entry;
  wardrobe: WardrobeItem[];
  saved: boolean;
  message: string | null;
  onBack: () => void;
  onSave: () => void;
  onAgain: () => void;
  onPrevious?: () => void;
  onChange: (s: Slot) => void;
  onDelete: () => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const insets = useSafeAreaInsets();
  const { width, height } = useWindowDimensions();
  const [reporting, setReporting] = useState(false);
  const w = Math.min(width, 640);
  const photo = entry.renders?.[0];
  const outfit = entry.rec.outfits[0];
  const byId = new Map<string, TryonVerdict>((entry.tryon?.pieces ?? []).map((p) => [p.id, p]));

  const noteFor = (pieceId?: string | null) => {
    const v = pieceId ? byId.get(pieceId) : undefined;
    if (!v?.verdict) return t.tryonUnchecked;
    if (v.verdict === 'ok') return t.tryonOk;
    return v.note || (v.verdict === 'minor' ? t.tryonMinor : t.tryonWrong);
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
          <IconButton icon="chevron-left" label={t.back} onPress={onBack} />
        </View>
      </View>

      <View style={styles.actions}>
        <Button
          label={saved ? t.tryonSaved : t.tryonSave}
          icon={saved ? 'check' : undefined}
          kind={saved ? 'ghost' : 'primary'}
          onPress={onSave}
          disabled={saved}
          style={{ flex: 1 }}
        />
        <Button label={t.tryonAgain} kind="ghost" onPress={onAgain} />
      </View>
      {message && (
        <Txt v="small" color={C.muted} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {message}
        </Txt>
      )}
      {onPrevious && (
        <Pressable accessibilityRole="button" onPress={onPrevious} style={styles.link}>
          <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
            {t.tryonPrev}
          </Txt>
        </Pressable>
      )}

      <View style={styles.rows}>
        {outfit.items.map((it) => {
          const own = wardrobe.find((x) => x.id === it.wardrobe_id);
          return (
            <View key={it.wardrobe_id ?? it.name} style={styles.row}>
              <PiecePic item={own} style={styles.rowPic} />
              <View style={{ flex: 1 }}>
                <Txt v="body" numberOfLines={2}>
                  {it.name}
                </Txt>
                <Txt v="tiny" color={C.muted}>
                  {own ? noteFor(it.wardrobe_id) : t.tryonGone}
                </Txt>
              </View>
              <Button small kind="ghost" label={t.tryonChange} onPress={() => onChange(it.slot)} />
            </View>
          );
        })}
      </View>
      <Txt v="tiny" color={C.muted} style={{ marginTop: S.lg }}>
        {t.tryonNote}
      </Txt>
      <View style={styles.links}>
        <View>
          <ReportLink label={t.reportImage} onPress={() => setReporting(true)} />
        </View>
        {saved && (
          <Pressable accessibilityRole="button" onPress={onDelete} style={styles.link}>
            <Txt v="tiny" color={C.muted} style={{ textDecorationLine: 'underline' }}>
              {t.delete}
            </Txt>
          </Pressable>
        )}
      </View>
      <ReportSheet target={reporting ? 'image' : null} onClose={() => setReporting(false)} entry={entry} outfit={outfit} index={0} />
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    rail: { marginHorizontal: -S.gutter, flexGrow: 0 },
    railIn: { gap: 8, paddingHorizontal: S.gutter, paddingVertical: 2 },
    grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: '2.5%', rowGap: S.lg, marginTop: S.lg },
    tile: { width: '31.6%' },
    tilePic: { width: '100%', aspectRatio: 0.85, borderWidth: 2 },
    tick: { position: 'absolute', top: 8, right: 8 },
    tray: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    trayPiece: { width: 48, height: 56, borderRadius: 12 },
    trayEmpty: { borderWidth: 1, borderStyle: 'dashed', borderColor: C.muted, alignItems: 'center', justifyContent: 'center' },
    wait: { flex: 1, justifyContent: 'center', gap: 36 },
    waitRow: { flexDirection: 'row', gap: 8 },
    bar: { height: 2, backgroundColor: C.rule, marginTop: S.xl },
    photo: { marginHorizontal: -S.gutter, backgroundColor: C.board, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
    back: { position: 'absolute', left: S.md, borderRadius: R.pill, backgroundColor: C.paper },
    actions: { flexDirection: 'row', gap: 8, marginTop: S.lg },
    link: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' },
    links: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.sm, minHeight: 44 },
    rows: { marginTop: S.lg, borderTopWidth: 1, borderTopColor: C.rule },
    row: { flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: S.md, borderBottomWidth: 1, borderBottomColor: C.rule },
    rowPic: { width: 52, height: 60, borderRadius: 12 },
  }),
);
