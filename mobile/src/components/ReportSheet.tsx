import Feather from '@expo/vector-icons/Feather';
import { useRef, useState } from 'react';
import { KeyboardAvoidingView, Modal, Platform, Pressable, ScrollView, StyleSheet, TextInput, View, type ScrollViewInstance } from 'react-native';

import { Backdrop, Button, Chip, IconButton, Txt } from '@/components/ui';
import { ApiError, discoverReport, reportContent, type ReportReason, type ReportTarget, type ShareReportReason } from '@/lib/api';
import { splitLeak } from '@/lib/format';
import { useLocale, useT } from '@/lib/i18n';
import { hasFeeling } from '@/lib/journal';
import { track } from '@/lib/monitoring';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import type { Entry, Outfit } from '@/lib/types';
import { useKeyboardReveal } from '@/lib/useKeyboardReveal';

const REASONS: ReportReason[] = ['inappropriate', 'broken', 'other'];

/** Small "Report" link shown under the photo and under the outfit's description. */
export function ReportLink({ label, onPress }: { label: string; onPress: () => void }) {
  const C = useColors();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      hitSlop={8}
      style={({ pressed }) => [{ flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', minHeight: 44, marginVertical: -8 }, pressed && { opacity: 0.6 }]}>
      <Feather name="flag" size={13} color={C.textFaint} />
      <Txt v="tiny" color={C.textFaint} style={{ textDecorationLine: 'underline' }}>
        {label}
      </Txt>
    </Pressable>
  );
}

/** Report AI content (the realistic photo or the outfit text): a reason, an optional note. The photo is never sent. */
export function ReportSheet({
  target,
  onClose,
  entry,
  outfit,
  index,
  onRedraw,
}: {
  target: ReportTarget | null;
  onClose: () => void;
  entry: Entry;
  outfit: Outfit;
  index: number;
  /** makes the photo again for free, when the server offers it for one that came out broken */
  onRedraw?: (imageId: string) => void;
}) {
  const t = useT();
  const locale = useLocale();
  const imageId = target === 'image' && onRedraw ? entry.imageIds?.[index] : undefined;
  return (
    <ReportForm<ReportReason>
      open={!!target}
      onClose={onClose}
      title={target === 'image' ? t.reportImage : t.reportText}
      sub={t.reportSub}
      reasons={REASONS.map((r) => ({
        key: r,
        label: r === 'broken' ? (target === 'image' ? t.reportBrokenImage : t.reportBrokenText) : t.reportReason[r],
      }))}
      note={t.reportPrivacy}
      offer={imageId ? { text: t.redrawReady, label: t.redrawCta, go: () => onRedraw!(imageId) } : undefined}
      send={async (reason, note) => {
        const text = splitLeak(outfit.why ?? '', outfit.tip);
        const { redraw } = await reportContent({
          target: target!,
          ...(imageId ? { image_id: imageId } : {}),
          reason,
          note,
          entry_id: entry.id.slice(0, 64),
          outfit_index: index,
          title: outfit.title.slice(0, 80),
          emotion: (entry.tryon ? t.tryonTag : hasFeeling(entry) ? t.emotion[entry.rec.dominant] : entry.discover ? t.discoverFrom : t.plainFrom).slice(0, 30),
          items: outfit.items.slice(0, 8).map((i) => i.name.slice(0, 60)),
          text: [text.why, text.tip].filter(Boolean).join('\n').slice(0, 1200),
          locale,
        });
        track('content_report');
        return !!redraw;
      }}
    />
  );
}

const SHARE_REASONS: ShareReportReason[] = ['inappropriate', 'broken', 'spam', 'name'];

/** Report someone's outfit in Discover: a reason only, there is nothing to write. */
export function ShareReportSheet({ id, named, open, onClose }: { id: string; /** it shows a name */ named: boolean; open: boolean; onClose: () => void }) {
  const t = useT();
  return (
    <ReportForm<ShareReportReason>
      open={open}
      onClose={onClose}
      title={t.discoverReportTitle}
      sub={t.discoverReportSub}
      reasons={SHARE_REASONS.filter((r) => named || r !== 'name').map((r) => ({ key: r, label: t.discoverReason[r] }))}
      send={async (reason) => {
        await discoverReport(id, reason);
      }}
    />
  );
}

function ReportForm<K extends string>({
  open,
  onClose,
  title,
  sub,
  reasons,
  note: privacy,
  offer,
  send: deliver,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  sub: string;
  reasons: { key: K; label: string }[];
  /** what happens to the note; without it there is no note field */
  note?: string;
  /** shown after sending when `send` answers true */
  offer?: { text: string; label: string; go: () => void };
  send: (reason: K, note: string) => Promise<boolean | void>;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const scroller = useRef<ScrollViewInstance>(null);
  const reveal = useKeyboardReveal(scroller, 88); // and the send button
  const [reason, setReason] = useState<K | null>(null);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [offered, setOffered] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const close = () => {
    setReason(null);
    setNote('');
    setDone(false);
    setOffered(false);
    setError(null);
    onClose();
  };

  const send = async () => {
    if (!reason || busy) return;
    setBusy(true);
    setError(null);
    try {
      setOffered((await deliver(reason, note.trim())) === true);
      setDone(true);
    } catch (e) {
      setError(e instanceof ApiError && e.code === 'network' ? t.errNetwork : e instanceof ApiError && e.code === 'rate' ? t.reportTooMany : t.errGeneric);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal visible={open} transparent animationType="fade" onRequestClose={close} aria-label={title}>
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={styles.backdrop}>
        <Backdrop onPress={close} />
        <View style={styles.sheet} accessibilityViewIsModal>
          <View style={styles.head}>
            <Txt v="h3" accessibilityRole="header" style={{ flex: 1 }}>
              {title}
            </Txt>
            <IconButton icon="x" label={t.close} onPress={close} />
          </View>
          {done ? (
            <>
              <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
                {t.reportThanks}
                {offered && offer ? ` ${offer.text}` : ''}
              </Txt>
              {offered && offer && (
                <Button
                  label={offer.label}
                  onPress={() => {
                    close();
                    offer.go();
                  }}
                  style={{ marginTop: S.xl }}
                  testID="redraw"
                />
              )}
              <Button label={t.close} kind={offered && offer ? 'ghost' : 'primary'} onPress={close} style={{ marginTop: offered && offer ? S.sm : S.xl }} />
            </>
          ) : (
            <ScrollView ref={scroller} {...reveal} style={{ flexGrow: 0 }} keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false}>
              <Txt v="small" color={C.textDim} style={{ marginTop: S.xs }}>
                {sub}
              </Txt>
              <View style={styles.reasons} accessibilityRole="radiogroup">
                {reasons.map((r) => (
                  <Chip key={r.key} label={r.label} selected={reason === r.key} onPress={() => setReason(r.key)} />
                ))}
              </View>
              {!!privacy && (
                <>
                  <Txt v="smallSemi" color={C.textDim} style={{ marginTop: S.lg, marginBottom: 6 }}>
                    {t.reportNote}
                  </Txt>
                  <TextInput
                    keyboardAppearance={C.scheme}
                    value={note}
                    onChangeText={setNote}
                    placeholder={t.reportNotePh}
                    placeholderTextColor={C.textFaint}
                    maxLength={500}
                    autoComplete="off"
                    multiline
                    style={styles.input}
                    accessibilityLabel={t.reportNote}
                  />
                </>
              )}
              {error && (
                <Txt v="small" color={C.danger} style={{ marginTop: S.sm }}>
                  {error}
                </Txt>
              )}
              <Button label={t.reportSend} onPress={send} loading={busy} disabled={!reason} style={{ marginTop: S.lg }} />
              {!!privacy && (
                <Txt v="tiny" color={C.textFaint} style={{ marginTop: S.md }}>
                  {privacy}
                </Txt>
              )}
            </ScrollView>
          )}
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    backdrop: {
      flex: 1,
      justifyContent: 'flex-end',
      alignItems: 'center',
      backgroundColor: C.scheme === 'light' ? 'rgba(20,20,20,0.35)' : 'rgba(0,0,0,0.6)',
    },
    sheet: {
      width: '100%',
      maxWidth: 520,
      maxHeight: '92%',
      backgroundColor: C.bg,
      borderTopLeftRadius: R.card + 4,
      borderTopRightRadius: R.card + 4,
      padding: S.gutter,
      paddingBottom: S.xxl,
    },
    head: { flexDirection: 'row', alignItems: 'center', gap: S.md },
    reasons: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.lg },
    input: {
      minHeight: 92,
      paddingHorizontal: 16,
      paddingTop: 14,
      paddingBottom: 14,
      borderRadius: R.input,
      backgroundColor: C.surface,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
      textAlignVertical: 'top',
      ...(Platform.OS === 'web' ? ({ outlineStyle: 'none' } as object) : null),
    },
  }),
);
