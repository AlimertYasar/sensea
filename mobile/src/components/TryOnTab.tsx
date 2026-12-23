import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Animated, Easing, Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';

import { PiecePic } from '@/components/PiecePic';
import { Check } from '@/components/Selection';
import { Button, Screen, Txt } from '@/components/ui';
import { getMe, tryonModelUrl } from '@/lib/api';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { saveJpeg } from '@/lib/media';
import { track } from '@/lib/monitoring';
import { newId, useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import { LAYERS, type Layer, layerOf, lookKey, toggle, tryonEntry, tryonPhoto } from '@/lib/tryon';
import { cancelDress, dress, isDrawn, startOver, undo, useTryon } from '@/lib/tryonStore';
import type { WardrobeItem } from '@/lib/types';

// Demo, off for users (the owner put it aside for now): every tap dresses the model at once, without the "dress" button
const ONE_BY_ONE = process.env.EXPO_PUBLIC_TRYON_ONE_BY_ONE === '1';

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
  const { look, past, made, target, left, error, savedId } = useTryon();
  const saved = useStore((s) => !!savedId && s.entries.some((e) => e.id === savedId));
  const items = useMemo(() => wardrobe.filter(tryonPhoto), [wardrobe]);
  const layers = LAYERS.filter((l) => items.some((w) => layerOf(w) === l));
  const [open, setOpen] = useState<Layer | null>(null);
  const [picked, setPicked] = useState<WardrobeItem[] | null>(null);
  const [out, setOut] = useState(false); // asked for a drawing with no credits left
  const [noModel, setNoModel] = useState(false);

  useEffect(() => {
    track('tryon_view');
    getMe(installId)
      .then((me) => useTryon.setState({ left: me.tryons_left ?? null }))
      .catch(() => {});
  }, [installId]);

  const busy = !!target;
  const layer = open && layers.includes(open) ? open : layers[0];
  const list = items.filter((w) => layerOf(w) === layer);

  const go = (to: WardrobeItem[]) => {
    const free = isDrawn(to, fit, { look, made });
    setOut(left === 0 && !free);
    if (left === 0 && !free) return;
    void dress(to, fit, locale);
  };
  // starts from what is worn, so pieces can be added, swapped and taken off before the drawing
  const wanted = picked ?? look.pieces;
  const changed = lookKey(wanted) !== lookKey(look.pieces);

  const tapPiece = (w: WardrobeItem) => {
    if (ONE_BY_ONE) return go(toggle(look.pieces, w));
    setOut(false);
    setPicked(toggle(wanted, w));
  };

  const back = (action: () => void) => {
    setPicked(null);
    setOut(false);
    action();
  };

  const save = () => {
    if (!look.image || saved) return;
    const id = newId();
    const entry = tryonEntry(id, Date.now(), look.pieces, look.verdicts, saveJpeg('renders', `${id}-0`, look.image));
    useStore.getState().addEntry(entry);
    useTryon.setState({ savedId: id });
    track('tryon_saved');
  };

  const off = look.verdicts.filter((v) => v.verdict === 'wrong' || v.verdict === 'minor');
  const note = off
    .map((v) => {
      const name = look.pieces.find((p) => p.id === v.id)?.name;
      return name && `${name}: ${v.note || (v.verdict === 'minor' ? t.tryonMinor : t.tryonWrong)}`;
    })
    .filter(Boolean)
    .join('\n');
  const problem =
    out || error === 'quota'
      ? t.tryonNone
        : error === 'tryon_daily'
          ? t.tryonDaily
          : error === 'network'
            ? t.errNetwork
            : error === 'rate'
              ? t.errRate
              : error
                ? t.tryonFailed
                : null;
  const hint = left === 0 ? t.tryonNone : left !== null ? fmt(t.tryonLeft, { n: left }) : null;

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
  const photoH = Math.round(Math.min((column * 4) / 3, height * 0.42));

  const ready = !changed && !!look.image && !busy;
  const footer = (
    <View style={{ gap: S.sm }}>
      {problem && (
        <Txt v="small" color={C.ink2} accessibilityLiveRegion="polite">
          {problem}
        </Txt>
      )}
      {ready ? (
        <Button label={saved ? t.tryonSaved : t.tryonSave} icon={saved ? 'check' : undefined} onPress={save} disabled={saved} />
      ) : (
        <Button label={busy ? t.tryonBusy : t.tryonDress} onPress={() => go(wanted)} disabled={busy || !changed} />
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
          {busy && <Dressing pieces={target.filter((p) => !look.pieces.some((x) => x.id === p.id))} />}
        </View>
        <View style={styles.tools}>
          <Tool icon="corner-up-left" label={t.tryonUndo} onPress={() => back(undo)} disabled={busy || !past.length} />
          <Tool icon="refresh-ccw" label={t.tryonReset} onPress={() => back(startOver)} disabled={busy || !look.pieces.length} />
        </View>
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.rail} contentContainerStyle={styles.railIn}>
        {layers.map((l) => {
          const chosen = (target ?? wanted).find((p) => layerOf(p) === l);
          const isOpen = l === layer;
          return (
            <Pressable
              key={l}
              accessibilityRole="tab"
              accessibilityState={{ selected: isOpen }}
              aria-selected={isOpen}
              accessibilityLabel={chosen ? `${t.tryonLayer[l]}: ${chosen.name}` : t.tryonLayer[l]}
              onPress={() => setOpen(l)}
              style={({ pressed }) => [styles.slot, pressed && { opacity: 0.8 }]}>
              {chosen ? (
                <PiecePic item={chosen} style={{ ...styles.slotPic, borderColor: isOpen ? C.accent : C.rule }} />
              ) : (
                <View style={[styles.slotPic, styles.slotEmpty, isOpen && { borderColor: C.accent }]}>
                  <Feather name="plus" size={20} color={isOpen ? C.accent : C.muted} />
                </View>
              )}
              <Txt v="tiny" color={isOpen ? C.ink : C.muted} numberOfLines={1} style={{ marginTop: 4, textAlign: 'center' }}>
                {t.tryonLayer[l]}
              </Txt>
            </Pressable>
          );
        })}
      </ScrollView>
      <ScrollView key={layer} horizontal showsHorizontalScrollIndicator={false} style={styles.rail} contentContainerStyle={styles.railIn}>
        {list.map((w) => {
          const on = (target ?? wanted).some((p) => p.id === w.id);
          return (
            <Pressable
              key={w.id}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: on, disabled: busy }}
              aria-checked={on}
              accessibilityLabel={w.name}
              disabled={busy}
              onPress={() => tapPiece(w)}
              style={({ pressed }) => [styles.tile, pressed && { opacity: 0.8 }]}>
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
      </ScrollView>

      <Txt v="small" color={C.muted} style={{ marginTop: S.md }}>
        {note || (look.pieces.length ? t.tryonNote : ONE_BY_ONE ? t.tryonStart : t.tryonMultiHint)}
      </Txt>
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
    tool: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: C.paper3, borderWidth: 1, borderColor: C.rule },
    busy: { position: 'absolute', left: 10, right: 10, bottom: 10, padding: 10, borderRadius: 16, backgroundColor: C.paper, gap: 10 },
    busyRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
    busyPiece: { width: 36, height: 42, borderRadius: 10 },
    bar: { height: 2, backgroundColor: C.rule },
    slot: { width: 62 },
    slotPic: { width: 62, height: 62, borderWidth: 1.5 },
    slotEmpty: { borderRadius: 16, borderColor: C.rule, backgroundColor: C.paper2, alignItems: 'center', justifyContent: 'center' },
    rail: { marginHorizontal: -S.gutter, flexGrow: 0, marginTop: S.sm },
    railIn: { gap: 8, paddingHorizontal: S.gutter, paddingVertical: 2 },
    tile: { width: 92 },
    tilePic: { width: 92, height: 104, borderWidth: 2 },
    tick: { position: 'absolute', top: 6, right: 6 },
  }),
);
