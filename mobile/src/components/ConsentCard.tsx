import * as WebBrowser from 'expo-web-browser';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Button, Txt } from '@/components/ui';
import { API_URL, giveConsent } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { updateAccount, useSession } from '@/lib/session';
import { R, S, makeStyles, useColors } from '@/lib/theme';

/** For accounts made before the KVKK consent box: ask once, on Bugün. */
export function ConsentCard() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const account = useSession((s) => s.account);
  const [busy, setBusy] = useState(false);
  if (!account || account.consent !== false) return null;

  const accept = async () => {
    setBusy(true);
    try {
      await updateAccount((await giveConsent()).account);
    } catch {
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.card}>
      <Txt v="bodySemi">{t.consentTitle}</Txt>
      <Txt v="small" color={C.textDim}>
        {t.consentHint}
      </Txt>
      <View style={styles.row}>
        <Button label={t.consentRead} kind="ghost" onPress={() => WebBrowser.openBrowserAsync(`${API_URL}/kvkk`)} style={{ flex: 1 }} />
        <Button label={t.consentAccept} onPress={accept} loading={busy} style={{ flex: 1.4 }} />
      </View>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { marginTop: S.lg, padding: S.lg, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, gap: 6 },
    row: { flexDirection: 'row', gap: S.sm, marginTop: S.sm },
  }),
);
