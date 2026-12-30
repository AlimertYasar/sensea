import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, TextInput, View } from 'react-native';

import { ApiError, exportPass, type Proof } from '@/lib/api';
import { appleAvailable, googleAvailable, signInWithApple, signInWithGoogle } from '@/lib/auth/providers';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/session';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import { Button, Sheet, Txt } from './ui';

/** "Download my data": the password, or signing in once more, before the file with the whole journal is handed out. */
export function ExportSheet({ open, onClose, onPass }: { open: boolean; onClose: () => void; onPass: (pass: string) => void }) {
  const t = useT();
  return (
    <Sheet visible={open} onClose={onClose} title={t.dataDownload}>
      {open && <Body onPass={onPass} />}
    </Sheet>
  );
}

function Body({ onPass }: { onPass: (pass: string) => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const account = useSession((s) => s.account);
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState<null | 'password' | 'google' | 'apple'>(null);
  const [error, setError] = useState<string | null>(null);
  const [apple, setApple] = useState(false);
  useEffect(() => {
    void appleAvailable().then(setApple);
  }, []);
  const withPassword = !!account?.has_password;
  const providers = (['apple', 'google'] as const).filter((p) => account?.providers.includes(p) && (p === 'apple' ? apple : googleAvailable()));

  const prove = async (how: NonNullable<typeof busy>) => {
    if (busy) return;
    setBusy(how);
    setError(null);
    try {
      let proof: Proof;
      if (how === 'password') proof = { password };
      else {
        const r = how === 'google' ? await signInWithGoogle() : await signInWithApple();
        if (!r) return; // cancelled
        proof = { provider: how, id_token: r.idToken, nonce: r.nonce };
      }
      onPass((await exportPass(proof)).pass);
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'other';
      setError(code === 'LOGIN_FAILED' && how === 'password' ? t.dataWrongPassword : (t.authErr[code] ?? t.authErr.other));
    } finally {
      setBusy(null);
    }
  };

  return (
    <ScrollView style={{ flexGrow: 0 }} contentContainerStyle={{ gap: S.md }} keyboardShouldPersistTaps="handled" automaticallyAdjustKeyboardInsets>
      <Txt v="small" color={C.muted}>
        {withPassword ? t.dataProve : providers.length ? t.dataProveAgain : t.dataProveElsewhere}
      </Txt>
      {withPassword && (
        <>
          <TextInput
            keyboardAppearance={C.scheme}
            value={password}
            onChangeText={(v) => {
              setPassword(v);
              setError(null);
            }}
            placeholder={t.authPassword}
            placeholderTextColor={C.textFaint}
            accessibilityLabel={t.authPassword}
            secureTextEntry
            autoCapitalize="none"
            autoCorrect={false}
            autoComplete="current-password"
            textContentType="password"
            maxLength={200}
            returnKeyType="go"
            onSubmitEditing={() => password && void prove('password')}
            style={styles.input}
          />
          <Button label={t.dataGo} onPress={() => void prove('password')} loading={busy === 'password'} disabled={!password || !!busy} testID="data-go" />
        </>
      )}
      {providers.map((p) => (
        <Button key={p} kind="ghost" label={p === 'apple' ? t.authApple : t.authGoogle} onPress={() => void prove(p)} loading={busy === p} disabled={!!busy} />
      ))}
      <View>
        {error && (
          <Txt v="small" color={C.danger} accessibilityLiveRegion="assertive">
            {error}
          </Txt>
        )}
      </View>
    </ScrollView>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    input: { height: 52, paddingHorizontal: 16, borderRadius: R.input, backgroundColor: C.surface, color: C.text, fontFamily: F.body, fontSize: 16 },
  }),
);
