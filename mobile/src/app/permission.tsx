// Asked before anything is sent to the AI companies for the first time, as a guest too (lib/askAi.ts opens it).
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Button, IconButton, Panel, Screen, Txt } from '@/components/ui';
import { ApiError, legalUrl } from '@/lib/api';
import { aiNow, answerAi, permissionClosed } from '@/lib/askAi';
import { useLocale, useT } from '@/lib/i18n';
import { goBack } from '@/lib/openTab';
import { S, makeStyles, useColors } from '@/lib/theme';

export default function Permission() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const saving = useRef(false);

  useEffect(
    () => () => {
      // closed in any way without an answer, a swipe included, is "not now"
      if (aiNow() === 'ask' && !saving.current) void answerAi(false);
      permissionClosed();
    },
    [],
  );

  const allow = async () => {
    setBusy(true);
    setError(null);
    saving.current = true;
    try {
      await answerAi(true);
      goBack();
    } catch (e) {
      setError(t.authErr[e instanceof ApiError ? e.code : 'other'] ?? t.authErr.other);
      setBusy(false);
    } finally {
      saving.current = false;
    }
  };

  return (
    <Screen
      edges={['top', 'bottom']}
      sheet
      footer={
        <>
          {error && (
            <Txt v="small" color={C.danger} style={{ marginBottom: S.sm }} accessibilityLiveRegion="assertive">
              {error}
            </Txt>
          )}
          <Button label={t.aiAllow} onPress={allow} loading={busy} testID="ai-allow" />
          <Button label={t.aiLater} kind="ghost" onPress={() => goBack()} disabled={busy} style={{ marginTop: S.sm }} testID="ai-later" />
          <Txt v="small" color={C.muted} style={{ marginTop: S.md, textAlign: 'center' }}>
            {t.aiFooter}
          </Txt>
        </>
      }>
      <View style={styles.close}>
        <IconButton icon="x" label={t.close} onPress={() => goBack()} />
      </View>
      <Txt v="h1" accessibilityRole="header">
        {t.aiTitle}
      </Txt>
      <Txt v="body" color={C.ink2} style={{ marginTop: S.md }}>
        {t.aiIntro}
      </Txt>
      <Panel style={{ marginTop: S.xl, gap: S.lg }}>
        <View style={{ gap: S.xs }}>
          <Txt v="title">Anthropic (Claude)</Txt>
          <Txt v="body" color={C.ink2}>
            {t.aiAnthropic}
          </Txt>
        </View>
        <View style={styles.second}>
          <Txt v="title">fal.ai</Txt>
          <Txt v="body" color={C.ink2}>
            {t.aiFal}
          </Txt>
        </View>
      </Panel>
      <Txt v="small" color={C.muted} style={{ marginTop: S.lg }}>
        {t.aiKeep}
      </Txt>
      <Pressable accessibilityRole="link" onPress={() => void WebBrowser.openBrowserAsync(legalUrl('consent', locale))} style={styles.read}>
        <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
          {t.aiRead}
        </Txt>
      </Pressable>
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    close: { flexDirection: 'row', justifyContent: 'flex-end', marginTop: S.sm },
    second: { gap: S.xs, borderTopWidth: 1, borderTopColor: C.rule, paddingTop: S.lg },
    read: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' },
  }),
);
