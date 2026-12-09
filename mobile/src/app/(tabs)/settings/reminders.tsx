import Feather from '@expo/vector-icons/Feather';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Row, Section } from '@/components/settings';
import { Screen, Toggle, TopBar, Txt } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { ensurePermission } from '@/lib/notifications';
import { useStore } from '@/lib/store';
import { F, S, makeStyles, useColors } from '@/lib/theme';

export default function ReminderSettings() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const profile = useStore((s) => s.profile);
  const setProfile = useStore((s) => s.setProfile);
  const [msg, setMsg] = useState<string | null>(null);

  const toggle = async (key: 'reminderOn' | 'weeklyOn' | 'eveningOn' | 'plannerOn', on: boolean) => {
    setMsg(null);
    if (!on) return setProfile({ [key]: false });
    const ok = await ensurePermission();
    if (!ok) return setMsg(t.notifDenied);
    setProfile({ [key]: true });
    track('reminder_on');
  };

  const step = (delta: number) => {
    const total = (profile.reminderHour * 60 + profile.reminderMinute + delta + 1440) % 1440;
    setProfile({ reminderHour: Math.floor(total / 60), reminderMinute: total % 60 });
  };
  const hhmm = `${String(profile.reminderHour).padStart(2, '0')}:${String(profile.reminderMinute).padStart(2, '0')}`;
  const pHour = profile.plannerHour ?? 21;
  const pMinute = profile.plannerMinute ?? 0;
  const stepPlanner = (delta: number) => {
    const total = (pHour * 60 + pMinute + delta + 1440) % 1440;
    setProfile({ plannerHour: Math.floor(total / 60), plannerMinute: total % 60 });
  };
  const plannerHhmm = `${String(pHour).padStart(2, '0')}:${String(pMinute).padStart(2, '0')}`;

  return (
    <Screen>
      <TopBar />
      <Txt v="h1" accessibilityRole="header">
        {t.remindersTitle}
      </Txt>
      <Txt v="small" color={C.textDim} style={{ marginTop: 6 }}>
        {t.notifWhy}
      </Txt>

      <Section>
        <Row
          label={t.reminderMorning}
          hint={t.reminderMorningHint}
          right={<Toggle value={profile.reminderOn} onChange={(v) => toggle('reminderOn', v)} label={t.reminderMorning} />}
        />
        {profile.reminderOn && (
          <View style={styles.time}>
            <Txt v="body" color={C.textDim} style={{ flex: 1 }}>
              {t.reminderTime}
            </Txt>
            <Pressable accessibilityRole="button" accessibilityLabel="-15" onPress={() => step(-15)} style={styles.stepBtn}>
              <Feather name="minus" size={18} color={C.text} />
            </Pressable>
            <Txt style={styles.clock} accessibilityLiveRegion="polite">
              {hhmm}
            </Txt>
            <Pressable accessibilityRole="button" accessibilityLabel="+15" onPress={() => step(15)} style={styles.stepBtn}>
              <Feather name="plus" size={18} color={C.text} />
            </Pressable>
          </View>
        )}
        <Row
          label={t.reminderEvening}
          hint={t.reminderEveningHint}
          right={<Toggle value={profile.eveningOn ?? false} onChange={(v) => toggle('eveningOn', v)} label={t.reminderEvening} />}
        />
        <Row
          label={t.reminderPlanner}
          hint={t.reminderPlannerHint}
          right={<Toggle value={profile.plannerOn ?? false} onChange={(v) => toggle('plannerOn', v)} label={t.reminderPlanner} />}
        />
        {profile.plannerOn && (
          <View style={styles.time}>
            <Txt v="body" color={C.textDim} style={{ flex: 1 }}>
              {t.reminderPlannerTime}
            </Txt>
            <Pressable accessibilityRole="button" accessibilityLabel="-15" onPress={() => stepPlanner(-15)} style={styles.stepBtn}>
              <Feather name="minus" size={18} color={C.text} />
            </Pressable>
            <Txt style={styles.clock} accessibilityLiveRegion="polite">
              {plannerHhmm}
            </Txt>
            <Pressable accessibilityRole="button" accessibilityLabel="+15" onPress={() => stepPlanner(15)} style={styles.stepBtn}>
              <Feather name="plus" size={18} color={C.text} />
            </Pressable>
          </View>
        )}
        <Row
          label={t.reminderWeekly}
          hint={t.reminderWeeklyHint}
          right={<Toggle value={profile.weeklyOn} onChange={(v) => toggle('weeklyOn', v)} label={t.reminderWeekly} />}
        />
      </Section>
      {msg && (
        <Txt v="small" color={C.textDim} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {msg}
        </Txt>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    time: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 64, borderBottomWidth: 1, borderBottomColor: C.line },
    stepBtn: { width: 40, height: 40, borderRadius: 20, borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center' },
    clock: { fontFamily: F.display, fontSize: 26, lineHeight: 30, color: C.text, minWidth: 84, textAlign: 'center' },
  }),
);
