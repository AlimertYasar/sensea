// Shown once to accounts that haven't accepted the current texts (`account.legal`); _layout.tsx keeps the rest of the app
// closed until then.
import { useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, View } from 'react-native';

import { ConsentBoxes } from '@/components/ConsentBoxes';
import { ExportSheet } from '@/components/ExportSheet';
import { Button, Screen, Txt } from '@/components/ui';
import { deleteMyAccount, signOut } from '@/lib/account';
import { ApiError, saveConsent } from '@/lib/api';
import { track } from '@/lib/monitoring';
import { ask } from '@/lib/confirm';
import { NO_BOXES, TEXTS_VERSION, boxesDone } from '@/lib/consent';
import { ExportLimit, downloadMyData } from '@/lib/exportData';
import { useT } from '@/lib/i18n';
import { updateAccount } from '@/lib/session';
import { S, makeStyles, useColors } from '@/lib/theme';

export default function Texts() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [boxes, setBoxes] = useState(NO_BOXES);
  const [busy, setBusy] = useState<null | 'go' | 'data' | 'out' | 'delete'>(null);
  const [error, setError] = useState<string | null>(null);
  const [proving, setProving] = useState(false);

  const run = async (what: NonNullable<typeof busy>, job: () => Promise<unknown>, failed?: string) => {
    setBusy(what);
    setError(null);
    try {
      await job();
    } catch (e) {
      setError(e instanceof ExportLimit ? t.dataLimit : failed ?? t.authErr[e instanceof ApiError ? e.code : 'other'] ?? t.authErr.other);
    } finally {
      setBusy(null);
    }
  };

  const go = () => {
    if (!boxesDone(boxes)) return setError(t.boxesNeeded);
    void run('go', async () => {
      const { account } = await saveConsent({ version: TEXTS_VERSION });
      await updateAccount(account); // opens the app
    });
  };

  const out = async () => {
    if (!(await ask(t.signOut, t.signOutConfirm, t.signOut, t.cancel, true))) return;
    void run('out', async () => {
      if (await signOut()) return;
      if (await ask(t.signOut, t.signOutUnsent, t.signOutAnyway, t.cancel, true)) await signOut(true);
    });
  };

  const remove = async () => {
    if (await ask(t.deleteAccount, t.deleteAccountConfirm, t.delete, t.cancel, true)) void run('delete', deleteMyAccount);
  };

  const download = (pass: string) => {
    setProving(false);
    track('data_export');
    void run('data', () => downloadMyData(pass), t.dataFailed);
  };

  const links = [
    ['data', t.dataDownload, () => setProving(true)],
    ['out', t.signOut, () => void out()],
    ['delete', t.deleteAccount, () => void remove()],
  ] as const;

  return (
    <Screen
      edges={['top', 'bottom']}
      footer={
        <>
          {(error || busy === 'data') && (
            <Txt v="small" color={error ? C.danger : C.muted} style={{ marginBottom: S.sm }} accessibilityLiveRegion="polite">
              {error ?? t.dataPreparing}
            </Txt>
          )}
          <Button label={t.textsGo} onPress={go} loading={busy === 'go'} disabled={!!busy} testID="texts-go" />
        </>
      }>
      <Txt v="h1" accessibilityRole="header" style={{ marginTop: S.xxl }}>
        {t.textsTitle}
      </Txt>
      <Txt v="body" color={C.ink2} style={{ marginTop: S.md }}>
        {t.textsIntro}
      </Txt>
      <ConsentBoxes
        value={boxes}
        onChange={(b) => {
          setBoxes(b);
          setError(null);
        }}
      />
      <View style={styles.links}>
        {links.map(([what, label, press]) => (
          <Pressable key={what} accessibilityRole="button" disabled={!!busy} onPress={press} style={styles.link}>
            {busy === what && <ActivityIndicator size="small" color={C.muted} />}
            <Txt v="smallSemi" color={what === 'delete' ? C.danger : C.ink} style={{ textDecorationLine: 'underline' }}>
              {label}
            </Txt>
          </Pressable>
        ))}
      </View>
      <ExportSheet open={proving} onClose={() => setProving(false)} onPass={download} />
    </Screen>
  );
}

const useStyles = makeStyles(() =>
  StyleSheet.create({
    links: { flexDirection: 'row', flexWrap: 'wrap', columnGap: S.xl, marginTop: S.xl },
    link: { flexDirection: 'row', alignItems: 'center', gap: S.xs, minHeight: 44 },
  }),
);
