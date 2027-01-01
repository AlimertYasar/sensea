import { useEffect, useState } from 'react';
import { Platform, StyleSheet, TextInput, View } from 'react-native';

import { Button, Sheet, Txt } from './ui';
import { ApiError, confirmEmail } from '@/lib/api';
import { useLocale, useT } from '@/lib/i18n';
import { updateAccount } from '@/lib/session';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';

/** Confirms the account's address with a code sent to it. Opening it sends one. */
export function VerifyEmail({ title, onClose }: { title?: string; onClose: () => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const [code, setCode] = useState('');
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(true);
  const [done, setDone] = useState(false);

  const said = (e: unknown) => {
    const c = e instanceof ApiError ? e.code : 'other';
    setNote({ ok: false, text: c === 'CODE_INVALID' ? t.verifyWrong : (t.authErr[c] ?? t.authErr.other) });
  };
  useEffect(() => {
    let live = true;
    confirmEmail(locale)
      .then(() => live && setNote({ ok: true, text: t.verifySent }))
      .catch((e) => live && said(e))
      .finally(() => live && setBusy(false));
    return () => {
      live = false;
    };
    // sent once, when the sheet opens
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const confirm = async () => {
    setBusy(true);
    try {
      const { account } = await confirmEmail(locale, code);
      setDone(true);
      setNote({ ok: true, text: t.verifyDone });
      await updateAccount(account);
    } catch (e) {
      said(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet visible title={title ?? t.verifyRow} onClose={onClose}>
      <View style={{ gap: S.md, paddingBottom: S.md }}>
        {note && (
          <Txt v="body" color={note.ok ? C.textDim : C.danger} accessibilityLiveRegion="polite">
            {note.text}
          </Txt>
        )}
        {done ? (
          <Button label={t.close} onPress={onClose} />
        ) : (
          <>
            <TextInput
              keyboardAppearance={C.scheme}
              value={code}
              onChangeText={(v) => setCode(v.replace(/\D/g, '').slice(0, 6))}
              placeholder="000000"
              placeholderTextColor={C.textFaint}
              keyboardType="number-pad"
              autoComplete="one-time-code"
              textContentType="oneTimeCode"
              style={styles.input}
              accessibilityLabel={t.authCode}
            />
            <Button label={t.verifyCta} onPress={confirm} loading={busy} disabled={code.length !== 6} />
          </>
        )}
      </View>
    </Sheet>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    input: {
      height: 52,
      paddingHorizontal: 16,
      borderRadius: R.input,
      backgroundColor: C.surface,
      color: C.text,
      fontFamily: F.bodySemi,
      fontSize: 16,
      letterSpacing: 6,
      ...(Platform.OS === 'web' ? ({ outlineStyle: 'none' } as object) : null),
    },
  }),
);
