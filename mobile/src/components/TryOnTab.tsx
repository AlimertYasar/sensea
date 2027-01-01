import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Animated, Easing, Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';

import { PiecePic } from '@/components/PiecePic';
import { Check } from '@/components/Selection';
import { Button, Screen, SegmentItem, Txt, useTextScale, useLargeText, SEG_SCALE } from '@/components/ui';
import { usePaysByPoint } from '@/lib/access';
import { getMe, tryonModelUrl } from '@/lib/api';
import { needAi } from '@/lib/askAi';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { saveJpeg } from '@/lib/media';
import { track } from '@/lib/monitoring';
import { newId, useStore } from '@/lib/store';
import { MAX_SCALE, R, S, makeStyles, useColors } from '@/lib/theme';
import { canOpen, goesUnder, isLayered, type Layer, layerOf, lookKey, MAX_PIECES, slotOf, SLOTS, toggle, tryonEntry, tryonPhoto, tuckFor, type Tucks, waistTop } from '@/lib/tryon';
import { cancelDress, dress, isDrawn, startOver, undo, useTryon } from '@/lib/tryonStore';
import type { Tuck, WardrobeItem } from '@/lib/types';

// Demo, off for users (the owner put it aside for now): every tap dresses the model at once, without the "dress" button
const ONE_BY_ONE = process.env.EXPO_PUBLIC_TRYON_ONE_BY_ONE === '1';
const LONGEST_LABEL = 62; // "Untucked", the widest word of the choices, at the normal text size
const BOTTOM = { slot: 'bottom', type: 'jeans' } as const; // any trousers, to ask whether a top can be tucked in at all

/**
 * The try-on tab of the wardrobe page: the model, a slot for each kind of piece the user owns, the pieces of the open slot,
 * and one button at the bottom that puts everything picked on in a single drawing (then saves it).
 */
export function TryOnTab({ header }: { header: React.ReactNode }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { width, height } = useWindowDimensions();
  const wardrobe = useStore((s) => s.wardrobe);
  const fit = useStore((s) => s.profile.fit);
  const installId = useStore((s) => s.installId);
  const pointsOn = useStore((s) => s.pointsOn);
  const byPoint = usePaysByPoint();
  const { look, past, made, target, left, points, error, tucks, savedId } = useTryon();
  const textScale = useTextScale();
  const large = useLargeText();
  const saved = useStore((s) => !!savedId && s.entries.some((e) => e.id === savedId));
  const items = useMemo(() => wardrobe.filter(tryonPhoto), [wardrobe]);
  const layers = SLOTS.filter((l) => items.some((w) => slotOf(w) === l));
  const [open, setOpen] = useState<Layer | null>(null);
  const [picked, setPicked] = useState<WardrobeItem[] | null>(null);
  const [choice, setChoice] = useState<boolean | null>(null); // the shirt over a T-shirt: open or buttoned
  const [full, setFull] = useState(false); // tapped one piece too many
  const [out, setOut] = useState(false); // asked for a drawing with no credits left
  const [noModel, setNoModel] = useState(false);

  useEffect(() => {
    track('tryon_view');
    getMe(installId)
      .then((me) => useTryon.setState({ left: me.tryons_left ?? null, points: me.points ?? null }))
      .catch(() => {});
  }, [installId]);

  const busy = !!target;
  const layer = open && layers.includes(open) ? open : layers[0];
  const list = items.filter((w) => slotOf(w) === layer);

  const openFor = (pieces: WardrobeItem[], chosen = choice) => (canOpen(pieces) ? (chosen ?? look.open ?? true) : undefined);
  const drawnBefore = (to: WardrobeItem[], open?: boolean, tuck?: Tuck) => isDrawn(to, fit, { look, made }, open, tuck);
  const go = (to: WardrobeItem[], chosen = choice, tucked: Tucks = tucks) => {
    setFull(false);
    const isOpen = openFor(to, chosen);
    const tuck = tuckFor(to, isOpen, tucked, look);
    const free = drawnBefore(to, isOpen, tuck);
    // none left and no point to ask about
    const none = left === 0 && !free && !pointsOn && !points;
    setOut(none);
    if (none) return;
    if (free) void dress(to, fit, locale, isOpen, tuck);
    else
      void needAi('tryon').then((ok) => {
        if (ok) void dress(to, fit, locale, isOpen, tuck);
      });
  };
  // starts from what is worn, so pieces can be added, swapped and taken off before the drawing
  const wanted = picked ?? look.pieces;
  const shirtOpen = openFor(wanted);
  const tuck = tuckFor(wanted, shirtOpen, tucks, look);
  const changed = lookKey(wanted, shirtOpen, tuck) !== lookKey(look.pieces, look.open, look.tuck);
  const samePieces = !!look.image && lookKey(wanted) === lookKey(look.pieces);
  const worn = target ?? wanted;

  const tapPiece = (w: WardrobeItem) => {
    const next = toggle(ONE_BY_ONE ? look.pieces : wanted, w);
    setFull(next.length > MAX_PIECES);
    if (next.length > MAX_PIECES) return;
    if (ONE_BY_ONE) return go(next);
    setOut(false);
    setPicked(next);
  };

  const tapOpen = (open: boolean) => {
    setChoice(open);
    chosen(open, tucks);
  };

  const tapTuck = (top: WardrobeItem, to: Tuck) => {
    if (to === tuck) return;
    const next = { ...tucks, [top.id]: to };
    useTryon.setState({ tucks: next });
    track('tryon_tuck_change');
    chosen(choice, next);
  };

  /** A choice never draws by itself (except in the demo); how these pieces were already drawn comes back at once, for free. */
  const chosen = (open: boolean | null, tucked: Tucks) => {
    setOut(false);
    const isOpen = openFor(wanted, open);
    if (ONE_BY_ONE) go(look.pieces, open, tucked);
    else if (samePieces && !busy && drawnBefore(wanted, isOpen, tuckFor(wanted, isOpen, tucked, look))) go(wanted, open, tucked);
  };

  const back = (action: () => void) => {
    setPicked(null);
    setChoice(null);
    setFull(false);
    setOut(false);
    action();
  };

  const save = () => {
    if (!look.image || saved || look.fixing) return;
    const id = newId();
    const entry = tryonEntry(id, Date.now(), look.pieces, look.verdicts, saveJpeg('renders', `${id}-0`, look.image), look.open, look.tuck);
    useStore.getState().addEntry(look.imageId ? { ...entry, imageIds: { 0: look.imageId } } : entry);
    useTryon.setState({ savedId: id });
    track('tryon_saved');
  };

  const notes = (kind: 'wrong' | 'minor') =>
    look.verdicts
      .filter((v) => v.verdict === kind)
      .map((v) => {
        const name = look.pieces.find((p) => p.id === v.id)?.name;
        return name && `${name}: ${v.note || (kind === 'minor' ? t.tryonMinor : t.tryonWrong)}`;
      })
      .filter(Boolean)
      .join('\n');
  const note = notes('minor');
  // a sweater left out was told only under the pieces, out of sight: what is really wrong stands above the button
  const wrong = look.fixing || busy ? '' : notes('wrong');
  const problem = full
    ? fmt(t.tryonFull, { n: MAX_PIECES })
    : out || error === 'quota'
      ? t.tryonNone
        : error === 'tryon_daily'
          ? t.tryonDaily
          : error === 'network'
            ? t.errNetwork
            : error === 'rate'
              ? t.errRate
            : error === 'no_redraw'
              ? t.redrawGone
              : error
                ? t.tryonFailed
                : null;
  const hint =
    left === 0 && (pointsOn || points)
      ? [t.tryonPoint, points ? fmt(t.pointsHave, { n: points }) + '.' : null].filter(Boolean).join(' ')
      : left === 0
        ? t.tryonNone
        : left !== null
          ? fmt(t.tryonLeft, { n: left })
          : null;

  if (!items.length)
    return (
      <Screen>
        {header}
        <View style={styles.empty}>
        <Txt v="body" color={C.muted} style={{ textAlign: 'center' }}>
          {t.tryonEmpty}
        </Txt>
        <Button label={t.addPiece} icon="plus" onPress={() => router.push('/wardrobe/add')} style={{ alignSelf: 'stretch' }} />
        </View>
      </Screen>
    );

  // the model whole (3:4) beside a column of buttons, low enough that the pieces show under it without scrolling
  const column = Math.min(width, 640) - S.gutter * 2 - 56;

  // The choices right above the button, each with the piece it is about. Two of them share a row while their words fit in it;
  // with large text or on a narrow phone they stack, and a caption goes above its choice.
  const canLayer = items.some((w) => layerOf(w) === 'shirt') && items.some((w) => goesUnder(w.type));
  const scale = Math.min(textScale, MAX_SCALE.smallSemi);
  const halfCell = ((Math.min(width, 640) - S.gutter * 2 - S.sm) / 2 - 8) / 2 - 8;
  const roomy = halfCell >= LONGEST_LABEL * scale;
  const top = waistTop(worn, shirtOpen);
  const nameOf = (p?: WardrobeItem) => (p && t.garment[p.type]) || p?.name || '';
  const choices = [
    canOpen(worn) && {
      key: 'front',
      name: nameOf(worn.find((p) => layerOf(p) === 'shirt')),
      options: [
        { label: t.tryonOpen, on: !!shirtOpen, tap: () => tapOpen(true) },
        { label: t.tryonButtoned, on: !shirtOpen, tap: () => tapOpen(false) },
      ],
    },
    top && {
      key: 'tuck',
      name: nameOf(top),
      options: [
        { label: t.tryonTuckIn, on: tuck === 'in', tap: () => tapTuck(top, 'in') },
        { label: t.tryonTuckOut, on: tuck === 'out', tap: () => tapTuck(top, 'out') },
      ],
    },
  ].filter((c) => !!c);
  const beside = roomy && choices.length === 1; // caption and choice on one line

  // on a short screen the photo leaves room for the choices, so the pieces don't slip under them when those come up
  const canTuck = layers.includes('bottom') && items.some((w) => slotOf(w) === 'base' && waistTop([w, BOTTOM]));
  const caption = 4 + 17 * Math.min(textScale, MAX_SCALE.tiny);
  const rows = roomy ? (canLayer ? 52 + caption : 52) : (canLayer && canTuck ? 2 : 1) * (52 + caption);
  const photoH = Math.round(Math.min((column * 4) / 3, height * 0.42, canLayer || canTuck ? Math.max(height - 495 - rows, 200) : Infinity));

  const underMid = isLayered(worn) && !canOpen(worn);
  const again = samePieces && changed && !drawnBefore(wanted, shirtOpen, tuck); // only a choice changed: a new drawing, one credit
  const ready = !changed && !!look.image && !busy;
  const footer = (
    <View style={{ gap: S.sm }}>
      {!!choices.length && (
        <View pointerEvents={busy ? 'none' : 'auto'} style={[{ gap: S.sm, flexDirection: roomy ? 'row' : 'column' }, busy && { opacity: 0.4 }]}>
          {choices.map((c) => (
            <View key={c.key} style={[roomy && { flex: 1 }, beside && styles.beside]}>
              <Txt v="tiny" color={C.muted} numberOfLines={beside ? 2 : 1} style={beside ? { flex: 1 } : styles.caption}>
                {c.name}
              </Txt>
              <View testID={`choice-${c.key}`} accessibilityRole="radiogroup" accessibilityLabel={c.name} style={[styles.choice, beside && { flex: 2 }]}>
                {c.options.map((o) => (
                  <SegmentItem key={o.label} role="radio" on={o.on} label={o.label} onPress={o.tap} style={styles.option} />
                ))}
              </View>
            </View>
          ))}
        </View>
      )}
      {!!wrong && !changed && (
        <Txt v="small" color={C.ink2} accessibilityLiveRegion="polite">
          {wrong}
        </Txt>
      )}
      {underMid && (!wrong || changed) && (
        <Txt v="small" color={C.muted}>
          {t.tryonUnderMid}
        </Txt>
      )}
      {problem && (
        <Txt v="small" color={C.ink2} accessibilityLiveRegion="polite">
          {problem}
        </Txt>
      )}
      {ready ? (
        <Button label={saved ? t.tryonSaved : t.tryonSave} icon={saved ? 'check' : undefined} onPress={save} disabled={saved || look.fixing} />
      ) : (
        <Button label={busy ? t.tryonBusy : again ? (byPoint ? t.tryonAgainPoint : t.tryonAgain) : byPoint && !drawnBefore(wanted, shirtOpen, tuck) ? t.tryonDressPoint : t.tryonDress} onPress={() => go(wanted)} disabled={busy || !changed} />
      )}
    </View>
  );

  return (
    <Screen footer={footer}>
      {header}
      <View style={styles.stage}>
        <View style={[styles.photo, { height: photoH, width: Math.round((photoH * 3) / 4) }]}>
          <Image
            source={{ uri: look.image ?? tryonModelUrl(fit) }}
            style={StyleSheet.absoluteFill}
            contentFit="cover"
            transition={250}
            onError={() => !look.image && setNoModel(true)}
            onLoad={() => setNoModel(false)}
            accessibilityLabel={look.pieces.length ? look.pieces.map((p) => p.name).join(', ') : t.tryonTitle}
          />
          {noModel && !look.image && (
            <Txt v="small" color={C.boardInk} style={{ textAlign: 'center', padding: S.lg }}>
              {t.tryonNoModel}
            </Txt>
          )}
          {!!look.fixing && !busy && (
            <View style={styles.fixing}>
              <ActivityIndicator size="small" color={C.accent} />
              <Txt v="tiny" style={{ flex: 1 }} accessibilityLiveRegion="polite">
                {t.tryonFixing}
              </Txt>
            </View>
          )}
          {busy && <Dressing pieces={target.filter((p) => !look.pieces.some((x) => x.id === p.id))} />}
        </View>
        <View style={styles.tools}>
          <Tool icon="corner-up-left" label={t.tryonUndo} onPress={() => back(undo)} disabled={busy || !past.length} />
          <Tool icon="refresh-ccw" label={t.tryonReset} onPress={() => back(startOver)} disabled={busy || !look.pieces.length} />
        </View>
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.rail} contentContainerStyle={styles.railIn} accessibilityRole="tablist">
        {layers.map((l) => {
          const inSlot = worn.filter((p) => slotOf(p) === l); // a T-shirt and the shirt over it, or one piece
          const chosen = inSlot.at(-1);
          const isOpen = l === layer;
          return (
            <Pressable
              key={l}
              accessibilityRole="tab"
              accessibilityState={{ selected: isOpen }}
              aria-selected={isOpen}
              accessibilityLabel={chosen ? `${t.tryonLayer[l]}: ${inSlot.map((p) => p.name).join(', ')}` : t.tryonLayer[l]}
              onPress={() => setOpen(l)}
              style={({ pressed }) => [styles.slot, large && styles.slotWide, pressed && { opacity: 0.8 }]}>
              {chosen ? (
                <View>
                  <PiecePic item={chosen} style={{ ...styles.slotPic, borderColor: isOpen ? C.accent : C.rule }} />
                  {inSlot.length > 1 && <PiecePic item={inSlot[0]} style={{ ...styles.slotUnder, borderColor: C.paper }} />}
                </View>
              ) : (
                <View style={[styles.slotPic, styles.slotEmpty, isOpen && { borderColor: C.accent }]}>
                  <Feather name="plus" size={20} color={isOpen ? C.accent : C.muted} />
                </View>
              )}
              <Txt v="tiny" color={isOpen ? C.ink : C.muted} numberOfLines={1} maxFontSizeMultiplier={SEG_SCALE} style={{ marginTop: 4, textAlign: 'center' }}>
                {t.tryonLayer[l]}
              </Txt>
            </Pressable>
          );
        })}
      </ScrollView>
      <ScrollView key={layer} horizontal showsHorizontalScrollIndicator={false} style={styles.rail} contentContainerStyle={styles.railIn}>
        {list.map((w) => {
          const on = worn.some((p) => p.id === w.id);
          const over = on && layerOf(w) === 'shirt' && isLayered(worn);
          return (
            <Pressable
              key={w.id}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: on, disabled: busy }}
              aria-checked={on}
              accessibilityLabel={over ? `${w.name}, ${t.tryonOver}` : w.name}
              disabled={busy}
              onPress={() => tapPiece(w)}
              style={({ pressed }) => [styles.tile, pressed && { opacity: 0.8 }]}>
              <PiecePic item={w} style={{ ...styles.tilePic, borderColor: on ? C.accent : 'transparent' }} />
              {on && (
                <View style={styles.tick}>
                  <Check on />
                </View>
              )}
              {over && (
                <View style={styles.over}>
                  <Txt v="tiny">{t.tryonOver}</Txt>
                </View>
              )}
              <Txt v="tiny" numberOfLines={large ? 2 : 1} style={{ marginTop: 6 }}>
                {w.name}
              </Txt>
            </Pressable>
          );
        })}
      </ScrollView>

      {/* one explanation at a time: the line above the button says what matters while a sweater covers the shirt */}
      {(!underMid || !!note || look.pieces.length > 0) && (
        <Txt v="small" color={C.muted} style={{ marginTop: S.md }}>
          {(!look.fixing && note) || (look.pieces.length ? t.tryonNote : ONE_BY_ONE ? t.tryonStart : t.tryonMultiHint)}
        </Txt>
      )}
      {hint && (
        <Txt v="tiny" color={C.muted} style={{ marginTop: S.xs }}>
          {hint}
        </Txt>
      )}
    </Screen>
  );
}

function Tool({ icon, label, onPress, disabled }: { icon: keyof typeof Feather.glyphMap; label: string; onPress: () => void; disabled: boolean }) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [styles.tool, disabled && { opacity: 0.4 }, pressed && { opacity: 0.7 }]}>
      <Feather name={icon} size={20} color={C.ink} />
    </Pressable>
  );
}

/** Over the photo while a drawing is made: what is going on, a bar that never claims to be done, and "cancel". */
function Dressing({ pieces }: { pieces: WardrobeItem[] }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [bar] = useState(() => new Animated.Value(0));
  const [long, setLong] = useState(false);
  useEffect(() => {
    const anim = Animated.sequence([
      Animated.timing(bar, { toValue: 0.85, duration: 20000, easing: Easing.out(Easing.quad), useNativeDriver: false }),
      Animated.timing(bar, { toValue: 0.98, duration: 70000, easing: Easing.linear, useNativeDriver: false }),
    ]);
    anim.start();
    const late = setTimeout(() => setLong(true), 25000);
    return () => {
      anim.stop();
      clearTimeout(late);
    };
  }, [bar]);
  return (
    <View style={styles.busy}>
      <View style={styles.busyRow}>
        {pieces.slice(0, 4).map((p) => (
          <PiecePic key={p.id} item={p} style={styles.busyPiece} />
        ))}
        <View style={{ flex: 1, minWidth: 80 }}>
          <Txt v="smallSemi" accessibilityLiveRegion="polite">
            {long ? t.tryonBusyLong : t.tryonBusy}
          </Txt>
          <Pressable accessibilityRole="button" onPress={cancelDress} hitSlop={12}>
            <Txt v="tiny" color={C.muted} style={{ textDecorationLine: 'underline' }}>
              {t.cancel}
            </Txt>
          </Pressable>
        </View>
      </View>
      <View style={styles.bar}>
        <Animated.View style={{ height: 2, backgroundColor: C.accent, width: bar.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }} />
      </View>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    empty: { alignItems: 'center', gap: S.lg, paddingVertical: S.xxxl },
    stage: { flexDirection: 'row', justifyContent: 'space-between', gap: 12, marginTop: S.lg },
    photo: { borderRadius: R.card, overflow: 'hidden', backgroundColor: C.board, alignItems: 'center', justifyContent: 'center' },
    tools: { gap: 10 },
    tool: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: C.outline },
    busy: { position: 'absolute', left: 10, right: 10, bottom: 10, padding: 10, borderRadius: 16, backgroundColor: C.paper, gap: 10 },
    fixing: { position: 'absolute', left: 10, right: 10, bottom: 10, paddingVertical: 8, paddingHorizontal: 10, borderRadius: 14, backgroundColor: C.paper, flexDirection: 'row', alignItems: 'center', gap: 8 },
    busyRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
    busyPiece: { width: 36, height: 42, borderRadius: 10 },
    bar: { height: 2, backgroundColor: C.rule },
    slot: { width: 62 },
    slotWide: { width: 84, alignItems: 'center' }, // the longest name ("Aksesuar", "Accessory") at SEG_SCALE
    slotPic: { width: 62, height: 62, borderWidth: 1.5 },
    slotEmpty: { borderRadius: 16, borderColor: C.rule, backgroundColor: C.paper2, alignItems: 'center', justifyContent: 'center' },
    slotUnder: { position: 'absolute', left: -2, bottom: -2, width: 28, height: 28, borderWidth: 1.5, borderRadius: 10 },
    beside: { flexDirection: 'row', alignItems: 'center', gap: S.md },
    caption: { marginLeft: 4, marginBottom: 4 },
    option: { paddingHorizontal: 4 },
    choice: { flexDirection: 'row', minHeight: 44, padding: 3, borderRadius: R.pill, borderWidth: 1, borderColor: C.rule, backgroundColor: C.paper2 },
    over: { position: 'absolute', left: 6, top: 80, paddingHorizontal: 8, paddingVertical: 1, borderRadius: R.pill, backgroundColor: C.paper },
    rail: { marginHorizontal: -S.gutter, flexGrow: 0, marginTop: S.sm },
    railIn: { gap: 8, paddingHorizontal: S.gutter, paddingVertical: 2 },
    tile: { width: 92 },
    tilePic: { width: 92, height: 104, borderWidth: 2 },
    tick: { position: 'absolute', top: 6, right: 6 },
  }),
);
