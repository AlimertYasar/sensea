import { useEffect, useState, useSyncExternalStore } from 'react';
import { ActivityIndicator, Alert, Platform, StyleSheet, TextInput, View } from 'react-native';

import { Row, Section } from '@/components/settings';
import { Button, Chip, Screen, Sheet, TopBar, Txt } from '@/components/ui';
import { deleteMyAccount, refreshAccount, signOut } from '@/lib/account';
import { ApiError, authConfig, changePassword } from '@/lib/api';
import { proveWith, useProveWith } from '@/lib/auth/prove';
import { signInWithApple, type ProviderResult } from '@/lib/auth/providers';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { readPoints, usePoints } from '@/lib/pointsStore';
import { updateAccount, useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { syncNow, useSyncStatus } from '@/lib/sync';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import { AGES, type Age } from '@/lib/types';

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

const tell = (title: string, message: string) =>
  Platform.OS === 'web' ? globalThis.alert?.(`${title}\n\n${message}`) : Alert.alert(title, message);

export default function AccountSettings() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const account = useSession((s) => s.account);
  const profileName = useStore((s) => s.profile.name);
  const age = useStore((s) => s.profile.age);
  const setProfile = useStore((s) => s.setProfile);
  const hasEntries = useStore((s) => s.entries.length > 0);
  const clearHistory = useStore((s) => s.clearHistory);
  const sync = useSyncExternalStore(useSyncStatus.subscribe, useSyncStatus.get, useSyncStatus.get);
  const [name, setName] = useState(profileName);
  const [ageOpen, setAgeOpen] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState<null | 'pw' | 'apple' | 'google' | 'out' | 'delete'>(null);
  const providers = useProveWith(account);
  const bought = usePoints((s) => s.view?.bought ?? 0);
  useEffect(() => {
    void readPoints(); // bought points go with the account: known before the question is asked
  }, []);

  const [appleEnds, setAppleEnds] = useState(false); // can the server end the link to Apple? Known before the tap (Safari)

  useEffect(() => {
    refreshAccount();
    authConfig().then((c) => setAppleEnds(!!c.apple_ends), () => {});
  }, []);

  if (!account) return null;

  const ageText = (a: Age | null) => a?.replace('-', '–') ?? t.ageUnset;
  const time = sync.last
    ? new Date(sync.last).toLocaleTimeString(locale === 'tr' ? 'tr-TR' : 'en-GB', { hour: '2-digit', minute: '2-digit' })
    : '';
  const status = sync.busy ? t.syncing : sync.error ? t.syncError : sync.last ? t.syncedAt.replace('{time}', time) : t.syncing;
  const fail = (e: unknown) => setMsg({ ok: false, text: t.authErr[e instanceof ApiError ? e.code : 'other'] ?? t.authErr.other });

  /** An account without a password signs in once more instead of typing the current one. */
  const savePassword = async (how: 'pw' | 'apple' | 'google') => {
    setBusy(how);
    setMsg(null);
    try {
      const proof = how === 'pw' ? { current } : await proveWith(how);
      if (!proof) return; // cancelled
      await changePassword(next, proof);
      setMsg({ ok: true, text: t.passwordChanged });
      setPwOpen(false);
      setCurrent('');
      setNext('');
      if (!account.has_password) updateAccount({ ...account, has_password: true, providers: [...account.providers, 'password'] });
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  };

  const byApple = account.providers.includes('apple');
  const askApple = byApple && appleEnds && providers.includes('apple');

  const remove = async (apple: ProviderResult | null) => {
    setBusy('delete');
    try {
      const ended = await deleteMyAccount(apple);
      if (byApple && !ended) tell(t.deleteAccount, t.appleByHand);
    } catch (e) {
      setBusy(null);
      fail(e);
    }
  };
  /** Apple wants the link to go with the account. It takes one more sign-in; not giving it never stops the deletion. */
  const removeWithApple = async () => {
    if (!askApple) return remove(null);
    setBusy('delete');
    const r = await signInWithApple().catch(() => null);
    if (r?.code) return remove(r);
    setBusy(null);
    confirm(t.deleteAccount, t.appleNotGiven, t.deleteAnyway, t.cancel, () => void remove(null));
  };

  return (
    <Screen>
      <TopBar />
      <Txt v="h1" accessibilityRole="header">
        {t.accountScreenTitle}
      </Txt>

      <Section>
        <View style={styles.nameRow}>
          <Txt v="body" style={{ width: 96 }}>
            {t.yourName}
          </Txt>
          <TextInput
            keyboardAppearance={C.scheme}
            value={name}
            onChangeText={setName}
            onEndEditing={() => setProfile({ name: name.trim() })}
            onBlur={() => setProfile({ name: name.trim() })}
            placeholder={t.namePlaceholder}
            placeholderTextColor={C.textFaint}
            maxLength={30}
            autoComplete="off"
            style={styles.nameInput}
            accessibilityLabel={t.yourName}
          />
        </View>
        <Row label={t.ageLabel} value={ageText(age)} onPress={() => setAgeOpen(true)} />
        <Row label={t.authEmail} value={account.email ?? '—'} />
        <Row label={t.signInWith} value={account.providers.map((p) => t.accountVia[p] ?? p).join(', ')} />
        <Row
          label={t.syncTitle}
          hint={status}
          chevron={false}
          right={sync.busy ? <ActivityIndicator size="small" color={C.textDim} /> : undefined}
          onPress={() => syncNow()}
        />
      </Section>

      <Section>
        {!!account.email && (
          <Row
            icon="key"
            label={account.has_password ? t.changePassword : t.setPassword}
            onPress={() => setPwOpen(!pwOpen)}
          />
        )}
        {pwOpen && (
          <View style={styles.pw}>
            {account.has_password && (
              <TextInput
                keyboardAppearance={C.scheme}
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
            {(account.has_password || providers.length > 0) && (
              <TextInput
                keyboardAppearance={C.scheme}
                value={next}
                onChangeText={setNext}
                placeholder={`${t.authNewPassword} (${t.authPasswordHint.toLocaleLowerCase(locale)})`}
                placeholderTextColor={C.textFaint}
                secureTextEntry
                autoComplete="new-password"
                textContentType="newPassword"
                style={styles.input}
                accessibilityLabel={t.authNewPassword}
              />
            )}
            {account.has_password ? (
              <Button
                label={t.save}
                onPress={() => void savePassword('pw')}
                loading={busy === 'pw'}
                disabled={next.length < 8 || !current || !!busy}
                style={{ minHeight: 48 }}
              />
            ) : (
              <>
                <Txt v="small" color={C.muted}>
                  {providers.length ? t.passwordProve : t.passwordProveElsewhere}
                </Txt>
                {providers.map((p) => (
                  <Button
                    key={p}
                    kind="ghost"
                    label={p === 'apple' ? t.authApple : t.authGoogle}
                    onPress={() => void savePassword(p)}
                    loading={busy === p}
                    disabled={next.length < 8 || !!busy}
                  />
                ))}
              </>
            )}
          </View>
        )}
        <Row
          icon="log-out"
          label={t.signOut}
          chevron={false}
          disabled={!!busy}
          right={busy === 'out' ? <ActivityIndicator size="small" color={C.text} /> : undefined}
          onPress={() =>
            confirm(t.signOut, t.signOutConfirm, t.signOut, t.cancel, async () => {
              setBusy('out');
              if (await signOut()) return;
              setBusy(null);
              confirm(t.signOut, t.signOutUnsent, t.signOutAnyway, t.cancel, () => {
                setBusy('out');
                void signOut(true);
              });
            })
          }
        />
      </Section>
      {msg && (
        <Txt v="small" color={msg.ok ? C.textDim : C.danger} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {msg.text}
        </Txt>
      )}

      <Section>
        <Row
          icon="trash-2"
          label={t.clearHistory}
          danger
          chevron={false}
          disabled={!hasEntries || !!busy}
          onPress={() => confirm(t.clearHistory, t.clearConfirm, t.delete, t.cancel, clearHistory)}
        />
      </Section>

      <Section note={t.deleteAccountNote}>
        <Row
          icon="user-x"
          label={t.deleteAccount}
          danger
          chevron={false}
          disabled={!!busy}
          right={busy === 'delete' ? <ActivityIndicator size="small" color={C.danger} /> : undefined}
          onPress={() =>
            confirm(t.deleteAccount, [t.deleteAccountConfirm, bought > 0 && fmt(t.deletePoints, { n: bought }), askApple && t.appleAsks].filter(Boolean).join('\n\n'), t.delete, t.cancel, () =>
              void removeWithApple(),
            )
          }
        />
      </Section>
      <Sheet visible={ageOpen} onClose={() => setAgeOpen(false)} title={t.ageLabel}>
        <Txt v="small" color={C.muted}>
          {t.ageHint}
        </Txt>
        <View style={styles.ages} accessibilityRole="radiogroup" accessibilityLabel={t.ageLabel}>
          {[null, ...AGES].map((a) => (
            <Chip
              key={a ?? 'none'}
              label={ageText(a)}
              selected={a === age}
              onPress={() => {
                setProfile({ age: a });
                setAgeOpen(false);
              }}
            />
          ))}
        </View>
      </Sheet>
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    nameRow: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 56, borderBottomWidth: 1, borderBottomColor: C.line },
    nameInput: { flex: 1, height: 44, color: C.text, fontFamily: F.body, fontSize: 16, textAlign: 'right' },
    ages: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.lg, marginBottom: S.md },
    pw: { gap: S.sm, paddingVertical: S.md, borderBottomWidth: 1, borderBottomColor: C.line },
    input: {
      height: 48,
      paddingHorizontal: 14,
      borderRadius: R.input,
      backgroundColor: C.surface,
      borderWidth: 1,
      borderColor: C.line,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
    },
  }),
);
