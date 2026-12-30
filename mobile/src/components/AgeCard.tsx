import { StyleSheet, View } from 'react-native';

import { AGES, sendAge, type Age } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { S, useColors } from '@/lib/theme';
import { Chip, IconButton, Panel, Txt } from './ui';

/** Asked once, after the first outfit, only for the daily totals: the profile keeps that it was asked, never the answer. */
export function AgeCard() {
  const C = useColors();
  const t = useT();
  const asked = useStore((s) => s.profile.ageAsked);
  const setProfile = useStore((s) => s.setProfile);
  if (asked) return null;
  const done = (age?: Age) => {
    setProfile({ ageAsked: true });
    if (age) void sendAge(age);
  };
  return (
    <Panel style={styles.card}>
      <View style={styles.head}>
        <Txt v="title" accessibilityRole="header" style={{ flex: 1, paddingTop: 10 }}>
          {t.ageTitle}
        </Txt>
        <IconButton icon="x" label={t.close} onPress={() => done()} />
      </View>
      <Txt v="small" color={C.muted}>
        {t.ageHint}
      </Txt>
      <View style={styles.chips}>
        {AGES.map((a) => (
          <Chip key={a} label={a.replace('-', '–')} onPress={() => done(a)} />
        ))}
        <Chip label={t.ageNone} onPress={() => done('none')} />
      </View>
    </Panel>
  );
}

const styles = StyleSheet.create({
  card: { marginTop: S.lg, paddingTop: S.sm },
  head: { flexDirection: 'row', alignItems: 'flex-start', gap: S.sm, marginRight: -10 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md },
});
