import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { router, usePreventRemove } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Platform, Pressable, StyleSheet, View } from 'react-native';

import { Button, IconButton, Screen, Txt, tap } from '@/components/ui';
import { cutoutGarment, productGarment, tagGarment } from '@/lib/api';
import {
  BATCH_MAX, batchCounts, createQueue, isWorking, newRow, processRow,
  type BatchDeps, type BatchLimits, type BatchRow,
} from '@/lib/batch';
import { GARMENT_SLOTS } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { resizeToBase64, saveJpeg, savePng } from '@/lib/media';
import { track } from '@/lib/monitoring';
import { newId, useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';

/** Several picked photos -> wardrobe pieces: each is recognised and turned into a product shot, then all are added. */
export function BatchAdd({ uris }: { uris: string[] }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const installId = useStore((s) => s.installId);
  const addItems = useStore((s) => s.addWardrobeItems);
  const [rows, setRows] = useState<BatchRow[]>(() => uris.slice(0, BATCH_MAX).map((uri, i) => newRow(`p${i}`, uri)));
  const [left, setLeft] = useState<number | null>(null);
  const [saved, setSaved] = useState(false);
  const [queue] = useState(() => createQueue());
  const [limits] = useState<BatchLimits>(() => ({ product: null }));
  const jobs = useRef(new Map<string, AbortController>());

  const start = (row: BatchRow) => {
    const ctrl = new AbortController();
    jobs.current.set(row.key, ctrl);
    const deps: BatchDeps = {
      resize: (uri) => resizeToBase64(uri, 768, 0.8),
      tag: (b64, signal) => tagGarment(b64, locale, installId, false, false, signal),
      product: async (b64, tag, signal) => {
        const res = await productGarment(
          { image_b64: b64, type: tag.type, color_hex: tag.color_hex, color_name: tag.color_name, details: tag.details ?? null },
          installId,
          signal,
        );
        // answers can arrive out of order: the lowest count is the newest
        setLeft((n) => (n === null ? res.remaining : Math.min(n, res.remaining)));
        return res.product_image;
      },
      cutout: async (b64, signal) => (await cutoutGarment(b64, installId, signal)).cutout,
    };
    queue.add(async () => {
      if (ctrl.signal.aborted) return;
      await processRow(row, deps, limits, ctrl.signal, (p) =>
        setRows((all) => all.map((r) => (r.key === row.key ? { ...r, ...p } : r))),
      );
    });
  };

  useEffect(() => {
    const running = jobs.current;
    rows.forEach(start);
    return () => running.forEach((c) => c.abort());
    // the picked photos start once, when the screen opens
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const retry = (row: BatchRow) => {
    const fresh: BatchRow = { ...row, stage: 'wait', error: null, note: null };
    setRows((all) => all.map((r) => (r.key === row.key ? fresh : r)));
    start(fresh);
  };

  const drop = (key: string) => {
    jobs.current.get(key)?.abort();
    setRows((all) => all.filter((r) => r.key !== key));
  };

  const leavePrevented = !saved && rows.length > 0;
  usePreventRemove(leavePrevented, ({ repeat }) => {
    const go = () => {
      setSaved(true);
      repeat();
    };
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(t.batchLeave)) go();
    } else {
      Alert.alert(t.batchLeaveTitle, t.batchLeave, [
        { text: t.cancel, style: 'cancel' },
        { text: t.batchLeaveOk, style: 'destructive', onPress: go },
      ]);
    }
  });

  // close once everything is added, or every photo was taken off the list
  useEffect(() => {
    if (saved || rows.length === 0) router.back();
  }, [saved, rows.length]);

  const save = () => {
    const now = Date.now();
    const items = rows.flatMap((r, i) => {
      if (r.stage !== 'done' || !r.photo || !r.tag) return [];
      const id = newId();
      const { type, name, color_hex, color_name, warmth } = r.tag;
      const finalName = name.trim() || t.garment[type] || type;
      return [{
        id,
        slot: GARMENT_SLOTS[type] ?? 'top',
        type,
        name: finalName,
        color_hex,
        color_name: color_name || finalName,
        warmth,
        photoUri: saveJpeg('wardrobe', id, r.photo.base64),
        ...(r.use === 'made' && r.made ? { cutoutUri: savePng('wardrobe', id, r.made) } : {}),
        createdAt: now - i,
      }];
    });
    addItems(items);
    items.forEach(() => track('wardrobe_add'));
    setSaved(true);
  };

  const n = batchCounts(rows);
  const limitNote = rows.find((r) => r.note === 'day' || r.note === 'month')?.note;
  const errorText = (code: string | null) =>
    code === 'not_garment' ? t.batchNotGarment : code === 'network' ? t.batchNetwork : code === 'quota' ? t.batchTagLimit : t.batchFailed;
  const working: Partial<Record<BatchRow['stage'], string>> = {
    wait: t.batchWait, tag: t.batchTagging, product: t.productWorking, bg: t.cutoutWorking,
  };

  return (
    <Screen
      edges={['top', 'bottom']}
      footer={<Button label={fmt(t.batchAdd, { n: n.ready })} icon="check" onPress={save} disabled={n.working > 0 || n.ready === 0} testID="batch-save" />}>
      <View style={styles.header}>
        <Txt v="h2" accessibilityRole="header" style={{ flex: 1 }}>
          {t.batchTitle}
        </Txt>
        <IconButton icon="x" label={t.close} onPress={() => router.back()} />
      </View>

      <Txt v="body" style={{ marginTop: S.sm }} accessibilityLiveRegion="polite" testID="batch-progress">
        {fmt(t.batchProgress, { d: n.ready, n: n.total })}
      </Txt>
      <View style={styles.track}>
        <View style={{ flex: n.ready + n.failed, backgroundColor: C.accent }} />
        <View style={{ flex: n.working }} />
      </View>
      <Txt v="small" color={C.muted}>
        {n.working ? [t.batchKeepOpen, left !== null ? fmt(t.productLeft, { n: left }) : null].filter(Boolean).join(' · ') : t.batchDone}
      </Txt>
      {uris.length > BATCH_MAX && (
        <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
          {fmt(t.batchTooMany, { n: BATCH_MAX })}
        </Txt>
      )}
      {limitNote && (
        <Txt v="small" color={C.text} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite" testID="batch-limit">
          {limitNote === 'day' ? t.batchDay : t.batchMonth}
        </Txt>
      )}

      <View style={{ marginTop: S.md }}>
        {rows.map((r) => {
          const busy = isWorking(r);
          const note =
            r.stage === 'error' ? errorText(r.error) : r.note === 'failed' ? t.batchNoProduct : r.tag?.needs_review ? t.batchReview : null;
          const canRetry = (r.stage === 'error' && r.error !== 'not_garment' && r.error !== 'quota') || (r.stage === 'done' && r.note === 'failed');
          return (
            <View key={r.key} style={styles.row} testID="batch-row">
              <View style={styles.thumbs}>
                <Thumb
                  uri={r.photo?.uri ?? r.source}
                  label={t.batchOriginal}
                  on={r.stage === 'done' && r.use === 'photo'}
                  onPress={r.made && !busy ? () => setRows((all) => all.map((x) => (x.key === r.key ? { ...x, use: 'photo' } : x))) : undefined}
                />
                {r.stage !== 'error' && (r.made || busy) && (
                  <Thumb
                    uri={r.made}
                    busy={busy}
                    contain
                    label={r.madeKind === 'bg' ? t.batchClean : t.batchProduct}
                    on={r.stage === 'done' && r.use === 'made'}
                    onPress={r.made && !busy ? () => setRows((all) => all.map((x) => (x.key === r.key ? { ...x, use: 'made' } : x))) : undefined}
                  />
                )}
              </View>
              <View style={styles.info}>
                <Txt v="bodySemi" numberOfLines={2}>
                  {r.tag?.name ?? (r.stage === 'error' ? t.batchFailed : working[r.stage])}
                </Txt>
                {r.tag && (
                  <View style={styles.meta}>
                    <View style={[styles.dot, { backgroundColor: r.tag.color_hex }]} />
                    <Txt v="tiny" color={C.muted} style={{ flex: 1 }} numberOfLines={2}>
                      {busy ? working[r.stage] : t.garment[r.tag.type]}
                    </Txt>
                  </View>
                )}
                {note && !busy && !(r.stage === 'error' && note === t.batchFailed) && (
                  <Txt v="tiny" color={r.stage === 'error' ? C.danger : C.muted}>
                    {note}
                  </Txt>
                )}
                {canRetry && (
                  <Button small kind="ghost" icon="refresh-cw" label={t.productRetry} onPress={() => retry(r)} style={styles.retry} testID="batch-retry" />
                )}
              </View>
              <IconButton icon="trash-2" label={t.batchRemove} color={C.muted} onPress={() => drop(r.key)} />
            </View>
          );
        })}
      </View>
    </Screen>
  );
}

/** One of a piece's two pictures; the ringed one goes into the wardrobe. */
function Thumb({ uri, label, on, busy, contain, onPress }: {
  uri: string | null;
  label: string;
  on: boolean;
  busy?: boolean;
  contain?: boolean;
  onPress?: () => void;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityLabel={label}
      accessibilityState={{ checked: on, disabled: !onPress, busy: !!busy }}
      disabled={!onPress}
      onPress={() => {
        tap();
        onPress?.();
      }}
      style={styles.thumb}>
      <View style={[styles.tile, on && styles.tileOn]}>
        {uri && <Image source={{ uri }} style={styles.image} contentFit={contain ? 'contain' : 'cover'} />}
        {busy && <ActivityIndicator color={C.boardInk} />}
        {on && (
          <View style={styles.check}>
            <Feather name="check" size={12} color={C.accentInk} />
          </View>
        )}
      </View>
      <Txt v="tiny" color={on ? C.text : C.muted} numberOfLines={1}>
        {label}
      </Txt>
    </Pressable>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.sm },
  track: { flexDirection: 'row', height: 4, borderRadius: 2, overflow: 'hidden', backgroundColor: C.rule, marginTop: S.sm, marginBottom: S.md },
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: S.md, paddingVertical: S.md, borderBottomWidth: 1, borderBottomColor: C.rule },
  thumbs: { flexDirection: 'row', gap: S.sm },
  thumb: { width: 68, gap: 4, alignItems: 'center' },
  tile: {
    width: 68, height: 85, borderRadius: R.board * 2, overflow: 'hidden', backgroundColor: C.board,
    alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: 'transparent',
  },
  tileOn: { borderColor: C.accent },
  image: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 },
  check: {
    position: 'absolute', right: 4, bottom: 4, width: 20, height: 20, borderRadius: 10,
    alignItems: 'center', justifyContent: 'center', backgroundColor: C.accent,
  },
  info: { flex: 1, gap: 4 },
  meta: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  dot: { width: 10, height: 10, borderRadius: 5, borderWidth: 1, borderColor: C.rule },
  retry: { alignSelf: 'flex-start', marginTop: 4, minHeight: 44 },
}));
