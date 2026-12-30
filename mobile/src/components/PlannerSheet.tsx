import { useRef, useState } from 'react';
import { KeyboardAvoidingView, Modal, Platform, Pressable, ScrollView, StyleSheet, TextInput, View, type ScrollViewInstance } from 'react-native';

import { Button, Chip, IconButton, Txt } from '@/components/ui';
import { EMOTIONS } from '@/lib/catalog';
import { useLocale, useT } from '@/lib/i18n';
import { ACTIVITIES, NOTE_MAX, makePlan, planFor, plannableDates, type Activity } from '@/lib/planner';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import type { EmotionKey } from '@/lib/types';
import { useKeyboardReveal } from '@/lib/useKeyboardReveal';

/** "Yarın neyin var?" — pick a day (up to 7 ahead), an activity, and optionally a mood and a short note. */
export function PlannerSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const t = useT();
  const styles = useStyles();
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={styles.backdrop}>
        <Pressable accessibilityLabel={t.close} style={StyleSheet.absoluteFill} onPress={onClose} />
        {visible && <PlannerForm onClose={onClose} />}
      </KeyboardAvoidingView>
    </Modal>
  );
}

function PlannerForm({ onClose }: { onClose: () => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const plans = useStore((s) => s.plans);
  const setPlan = useStore((s) => s.setPlan);
  const removePlan = useStore((s) => s.removePlan);
  const scroller = useRef<ScrollViewInstance>(null);
  const reveal = useKeyboardReveal(scroller, 4);
  const [now] = useState(() => new Date());
  const dates = plannableDates(now);
  const [date, setDate] = useState(dates[0]);
  const existing = planFor(plans, date);
  const [activity, setActivity] = useState<Activity | null>(existing?.activity ?? null);
  const [mood, setMood] = useState<EmotionKey | null>(existing?.mood ?? null);
  const [note, setNote] = useState(existing?.note ?? '');

  const pickDate = (d: string) => {
    setDate(d);
    const p = planFor(plans, d);
    setActivity(p?.activity ?? null);
    setMood(p?.mood ?? null);
    setNote(p?.note ?? '');
  };

  const dayLabel = (d: string, i: number) => {
    if (i === 0) return t.planTomorrowDay;
    const [y, m, day] = d.split('-').map(Number);
    return new Date(y, m - 1, day).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { weekday: 'short', day: 'numeric' });
  };

  const save = () => {
    if (!activity) return;
    const p = makePlan({ date, activity, note, mood }, new Date());
    if (p) setPlan(p);
    onClose();
  };

  return (
    <View style={styles.sheet} accessibilityViewIsModal>
      <View style={styles.head}>
        <Txt v="h3" accessibilityRole="header" style={{ flex: 1 }}>
          {t.planWhat}
        </Txt>
        <IconButton icon="x" label={t.close} onPress={onClose} />
      </View>
      <ScrollView ref={scroller} {...reveal} style={{ flexGrow: 0 }} keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false}>
        <Txt v="smallSemi" color={C.textDim} style={styles.label}>
          {t.planDay}
        </Txt>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.row}>
          {dates.map((d, i) => (
            <Chip key={d} label={dayLabel(d, i)} selected={date === d} onPress={() => pickDate(d)} />
          ))}
        </ScrollView>
        <Txt v="smallSemi" color={C.textDim} style={styles.label}>
          {t.planActivityLabel}
        </Txt>
        <View style={styles.wrap} accessibilityRole="radiogroup">
          {ACTIVITIES.map((a) => (
            <Chip key={a} label={t.planActivity[a]} selected={activity === a} onPress={() => setActivity(a)} />
          ))}
        </View>
        <Txt v="smallSemi" color={C.textDim} style={styles.label}>
          {t.planMood}
        </Txt>
        <View style={styles.wrap}>
          {EMOTIONS.map((k) => (
            <Chip key={k} label={t.emotion[k]} selected={mood === k} onPress={() => setMood(mood === k ? null : k)} />
          ))}
        </View>
        <Txt v="smallSemi" color={C.textDim} style={styles.label}>
          {t.planNote}
        </Txt>
        <TextInput
          keyboardAppearance={C.scheme}
          value={note}
          onChangeText={(v) => setNote(v.slice(0, NOTE_MAX))}
          placeholder={t.planNotePh}
          placeholderTextColor={C.textFaint}
          maxLength={NOTE_MAX}
          autoComplete="off"
          style={styles.input}
          accessibilityLabel={t.planNote}
        />
      </ScrollView>
      <Button label={t.planSave} onPress={save} disabled={!activity} style={{ marginTop: S.lg }} />
      {existing && (
        <Pressable
          accessibilityRole="button"
          onPress={() => {
            removePlan(date);
            onClose();
          }}
          hitSlop={6}
          style={{ alignSelf: 'center', marginTop: S.md, paddingVertical: 4 }}>
          <Txt v="smallSemi" color={C.danger}>
            {t.planDelete}
          </Txt>
        </Pressable>
      )}
    </View>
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
    label: { marginTop: S.lg, marginBottom: 8 },
    row: { gap: 8, paddingRight: S.gutter },
    wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
    input: {
      minHeight: 50,
      paddingHorizontal: 16,
      borderRadius: R.input,
      backgroundColor: C.surface,
      borderWidth: 1,
      borderColor: C.line,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
      ...(Platform.OS === 'web' ? ({ outlineStyle: 'none' } as object) : null),
    },
  }),
);
