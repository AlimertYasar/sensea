import Feather from '@expo/vector-icons/Feather';
import Constants from 'expo-constants';
import { useState } from 'react';
import { Linking, Platform, Pressable, StyleSheet, View } from 'react-native';

import { Button, Screen, tap, TopBar, Txt } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { S, makeStyles, useColors } from '@/lib/theme';

const CONTACT = process.env.EXPO_PUBLIC_CONTACT_EMAIL;

/** Common questions (tap to open) and the contact address. */
export default function Help() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [open, setOpen] = useState<number | null>(null);

  // the version and system help us answer; the user sees and sends the mail themselves
  const subject = encodeURIComponent(`Sensea ${Constants.expoConfig?.version ?? ''} (${Platform.OS})`);

  return (
    <Screen>
      <TopBar />
      <Txt v="h1" accessibilityRole="header">
        {t.helpRow}
      </Txt>

      <View style={styles.list}>
        {t.helpFaq.map(([q, a], i) => (
          <View key={q} style={styles.item}>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ expanded: open === i }}
              aria-expanded={open === i}
              onPress={() => {
                tap();
                setOpen(open === i ? null : i);
              }}
              style={({ pressed }) => [styles.q, pressed && { opacity: 0.6 }]}>
              <Txt v="body" style={{ flex: 1 }}>
                {q}
              </Txt>
              <Feather name={open === i ? 'chevron-up' : 'chevron-down'} size={20} color={C.muted} />
            </Pressable>
            {open === i && (
              <Txt v="body" color={C.muted} style={styles.a}>
                {a}
              </Txt>
            )}
          </View>
        ))}
      </View>

      {!!CONTACT && (
        <View style={{ marginTop: S.xxl }}>
          <Txt v="h2" accessibilityRole="header">
            {t.helpContact}
          </Txt>
          <Txt v="body" color={C.muted} style={{ marginTop: S.xs }}>
            {t.helpContactBody}
          </Txt>
          <Txt v="body" selectable style={{ marginTop: S.md }}>
            {CONTACT}
          </Txt>
          <Button
            label={t.helpContact}
            icon="mail"
            onPress={() => Linking.openURL(`mailto:${CONTACT}?subject=${subject}`).catch(() => {})}
            style={{ marginTop: S.lg }}
          />
        </View>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    list: { marginTop: S.xl, borderTopWidth: 1, borderTopColor: C.rule },
    item: { borderBottomWidth: 1, borderBottomColor: C.rule },
    q: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 56, paddingVertical: 10 },
    a: { paddingBottom: S.lg, paddingRight: S.xl },
  }),
);
