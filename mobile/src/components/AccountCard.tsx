import Feather from '@expo/vector-icons/Feather';
import { useEffect, useState, useSyncExternalStore } from 'react';
import { ActivityIndicator, Alert, Platform, Pressable, StyleSheet, TextInput, View } from 'react-native';

import { deleteMyAccount, signOut } from '@/lib/account';
import { ApiError, changePassword, getAccount } from '@/lib/api';
import { useLocale, useT } from '@/lib/i18n';
import { updateAccount, useSession } from '@/lib/session';
import { syncNow, useSyncStatus } from '@/lib/sync';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import { Button, Txt } from './ui';

function confirm(title: string, message: string, action: string, cancel: string, onYes: () => void) {
  if (Platform.OS === 'web') {
    if (globalThis.confirm?.(`${title}\n\n${message}`)) onYes();
    return;
  }
  Alert.alert(title, message, [
    { text: cancel, style: 'cancel' },
    { text: action, style: 'destructive', onPress: onYes },
  ]);
}

/** Profile > Account: who is signed in, sync status, password, sign out, delete account. */
export function AccountCard() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const account = useSession((s) => s.account);
  const sync = useSyncExternalStore(useSyncStatus.subscribe, useSyncStatus.get, useSyncStatus.get);
  const [pwOpen, setPwOpen] = useState(false);
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState<null | 'pw' | 'out' | 'delete'>(null);

  useEffect(() => {
    // refresh the account (e.g. a sign-in method added on another device)
    getAccount()
      .then(updateAccount)
      .catch(() => {});
  }, []);

  if (!account) return null;

  const time = sync.last
    ? new Date(sync.last).toLocaleTimeString(locale === 'tr' ? 'tr-TR' : 'en-GB', { hour: '2-digit', minute: '2-digit' })
    : '';
  const status = sync.busy ? t.syncing : sync.error ? t.syncError : sync.last ? t.syncedAt.replace('{time}', time) : '';

  const savePassword = async () => {
    setBusy('pw');
    setMsg(null);
    try {
      await changePassword(next, account.has_password ? current : undefined);
      setMsg({ ok: true, text: t.passwordChanged });
      setPwOpen(false);
      setCurrent('');
      setNext('');
      if (!account.has_password) updateAccount({ ...account, has_password: true, providers: [...account.providers, 'password'] });
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'other';
      setMsg({ ok: false, text: t.authErr[code] ?? t.authErr.other });
    } finally {
      setBusy(null);
    }
  };

  const doSignOut = () =>
    confirm(t.signOut, t.signOutConfirm, t.signOut, t.cancel, async () => {
      setBusy('out');
      await signOut();
    });

  const doDelete = () =>
    confirm(t.deleteAccount, t.deleteAccountConfirm, t.delete, t.cancel, async () => {
      setBusy('delete');
      try {
        await deleteMyAccount();
      } catch (e) {
        setBusy(null);
        const code = e instanceof ApiError ? e.code : 'other';
        setMsg({ ok: false, text: t.authErr[code] ?? t.authErr.other });
      }
    });

  return (
    <View style={styles.card}>
      <View style={styles.row}>
        <View style={styles.avatar}>
          <Txt v="bodySemi">{(account.name || account.email || '?').trim().charAt(0).toLocaleUpperCase()}</Txt>
        </View>
        <View style={{ flex: 1 }}>
          <Txt v="bodySemi" numberOfLines={1}>
            {account.email ?? account.name ?? t.accountTitle}
          </Txt>
          <Txt v="small" color={C.textDim} numberOfLines={1}>
            {account.providers.map((p) => t.accountVia[p] ?? p).join(' · ')}
          </Txt>
        </View>
      </View>

      {!!status && (
        <Pressable accessibilityRole="button" onPress={() => syncNow()} style={styles.sync} hitSlop={6}>
          {sync.busy ? (
            <ActivityIndicator size="small" color={C.textDim} />
          ) : (
            <Feather name={sync.error ? 'cloud-off' : 'check-circle'} size={14} color={sync.error ? C.danger : C.textDim} />
          )}
          <Txt v="small" color={sync.error ? C.danger : C.textDim} style={{ flex: 1 }}>
            {status}
          </Txt>
        </Pressable>
      )}

      <View style={styles.divider} />

      {!!account.email && (
        <Pressable accessibilityRole="button" onPress={() => setPwOpen(!pwOpen)} style={styles.action}>
          <Feather name="key" size={18} color={C.textDim} />
          <Txt v="bodySemi" style={{ flex: 1 }}>
            {account.has_password ? t.changePassword : t.setPassword}
          </Txt>
          <Feather name={pwOpen ? 'chevron-up' : 'chevron-down'} size={18} color={C.textFaint} />
        </Pressable>
      )}
      {pwOpen && (
        <View style={{ gap: S.sm, marginBottom: S.md }}>
          {account.has_password && (
            <TextInput
              value={current}
              onChangeText={setCurrent}
              placeholder={t.currentPassword}
              placeholderTextColor={C.textFaint}
              secureTextEntry
              autoComplete="current-password"
              textContentType="password"
              style={styles.input}
              accessibilityLabel={t.currentPassword}
            />
          )}
          <TextInput
            value={next}
            onChangeText={setNext}
            placeholder={`${t.authNewPassword} (${t.authPasswordHint.toLocaleLowerCase()})`}
            placeholderTextColor={C.textFaint}
            secureTextEntry
            autoComplete="new-password"
            textContentType="newPassword"
            style={styles.input}
            accessibilityLabel={t.authNewPassword}
          />
          <Button
            label={t.save}
            onPress={savePassword}
            loading={busy === 'pw'}
            disabled={next.length < 8 || (account.has_password && !current)}
            style={{ minHeight: 48 }}
          />
        </View>
      )}
      {msg && (
        <Txt v="small" color={msg.ok ? C.textDim : C.danger} style={{ marginBottom: S.sm }} accessibilityLiveRegion="polite">
          {msg.text}
        </Txt>
      )}

      <Pressable accessibilityRole="button" onPress={doSignOut} disabled={!!busy} style={styles.action}>
        {busy === 'out' ? <ActivityIndicator size="small" color={C.text} /> : <Feather name="log-out" size={18} color={C.textDim} />}
        <Txt v="bodySemi" style={{ flex: 1 }}>
          {t.signOut}
        </Txt>
      </Pressable>
      <Pressable accessibilityRole="button" onPress={doDelete} disabled={!!busy} style={styles.action}>
        {busy === 'delete' ? (
          <ActivityIndicator size="small" color={C.danger} />
        ) : (
          <Feather name="user-x" size={18} color={C.danger} />
        )}
        <Txt v="bodySemi" color={C.danger} style={{ flex: 1 }}>
          {t.deleteAccount}
        </Txt>
      </Pressable>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { backgroundColor: C.surface, borderRadius: R.card, padding: S.lg, marginTop: S.md },
    row: { flexDirection: 'row', alignItems: 'center', gap: S.md },
    avatar: {
      width: 40,
      height: 40,
      borderRadius: 20,
      backgroundColor: C.surfaceHigh,
      alignItems: 'center',
      justifyContent: 'center',
    },
    sync: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: S.md },
    divider: { height: 1, backgroundColor: C.line, marginVertical: S.md },
    action: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 44 },
    input: {
      height: 48,
      paddingHorizontal: 14,
      borderRadius: R.input,
      backgroundColor: C.bg,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
    },
  }),
);
