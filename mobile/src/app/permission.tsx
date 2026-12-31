// A small sheet, asked once before anything is sent to the AI companies, as a guest too (lib/askAi.ts opens it). It is a
// see-through page and not a Modal, so that any screen can wait for the answer.
import { useLocalSearchParams } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useRef, useState } from 'react';
import { Keyboard, Pressable, ScrollView } from 'react-native';

import { Button, SheetCard, Txt } from '@/components/ui';
import { ApiError, legalUrl } from '@/lib/api';
import { aiNow, answerAi, permissionClosed } from '@/lib/askAi';
import { useLocale, useT } from '@/lib/i18n';
import { goBack } from '@/lib/openTab';
import { S, useColors } from '@/lib/theme';

export default function Permission() {
  const C = useColors();
  const t = useT();
  const locale = useLocale();
  const { why } = useLocalSearchParams<{ why?: string }>();
  const reason = why ? t.aiWhy[why as keyof typeof t.aiWhy] : undefined;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const saving = useRef(false);

  useEffect(() => {
    Keyboard.dismiss();
    return () => {
      // closed in any way without an answer is "not now"
      if (aiNow() === 'ask' && !saving.current) void answerAi(false);
      permissionClosed();
    };
  }, []);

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
    <SheetCard page title={t.aiTitle} onClose={() => goBack()}>
      <ScrollView style={{ flexShrink: 1, flexGrow: 0 }} showsVerticalScrollIndicator={false}>
        {!!reason && (
          <Txt v="bodySemi" style={{ marginBottom: S.md }}>
            {reason}
          </Txt>
        )}
        <Txt v="body" color={C.ink2}>
          {t.aiIntro}
        </Txt>
        <Pressable
          accessibilityRole="link"
          onPress={() => void WebBrowser.openBrowserAsync(legalUrl('consent', locale))}
          style={{ minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' }}>
          <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
            {t.aiRead}
          </Txt>
        </Pressable>
      </ScrollView>
      {error && (
        <Txt v="small" color={C.danger} style={{ marginBottom: S.sm }} accessibilityLiveRegion="assertive">
          {error}
        </Txt>
      )}
      <Button label={t.aiAllow} onPress={allow} loading={busy} testID="ai-allow" style={{ marginTop: S.sm }} />
      <Button label={t.aiLater} kind="ghost" onPress={() => goBack()} disabled={busy} style={{ marginTop: S.sm }} testID="ai-later" />
    </SheetCard>
  );
}
