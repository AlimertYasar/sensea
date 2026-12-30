import Feather from '@expo/vector-icons/Feather';
import { Redirect } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Modal, Platform, Pressable, StyleSheet, TextInput, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import Svg, { Path } from 'react-native-svg';

import { PrivacyContent } from '@/components/PrivacyContent';
import { Button, Screen, Txt, tap } from '@/components/ui';
import { signedIn } from '@/lib/account';
import {
  ApiError,
  authConfig,
  forgotPassword,
  login,
  API_URL,
  loginApple,
  loginGoogle,
  register,
  resetPassword,
} from '@/lib/api';
import { appleAvailable, googleAvailable, signInWithApple, signInWithGoogle } from '@/lib/auth/providers';
import { useLocale, useT } from '@/lib/i18n';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { BUTTON_H, F, R, S, makeStyles, useColors } from '@/lib/theme';

type Mode = 'signup' | 'login' | 'forgot' | 'reset';

function GoogleMark() {
  return (
    <Svg width={18} height={18} viewBox="0 0 48 48">
      <Path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.6 5.4 2.6 13.2l7.9 6.2C12.4 13.6 17.7 9.5 24 9.5z" />
      <Path fill="#4285F4" d="M46.1 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.4c-.5 2.9-2.2 5.3-4.6 6.9l7.3 5.7c4.3-4 7-9.9 7-17.1z" />
      <Path fill="#FBBC05" d="M10.5 28.6c-.5-1.4-.8-3-.8-4.6s.3-3.2.8-4.6l-7.9-6.2C.9 16.6 0 20.2 0 24s.9 7.4 2.6 10.8l7.9-6.2z" />
      <Path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.3-5.7c-2 1.4-4.7 2.3-8.6 2.3-6.3 0-11.6-4.1-13.5-9.9l-7.9 6.2C6.6 42.6 14.6 48 24 48z" />
    </Svg>
  );
}

function AppleMark({ color }: { color: string }) {
  return (
    <Svg width={17} height={20} viewBox="0 0 17 20">
      <Path
        fill={color}
        d="M14.1 10.6c0-2.6 2.1-3.8 2.2-3.9-1.2-1.8-3.1-2-3.7-2-1.6-.2-3.1.9-3.9.9-.8 0-2-.9-3.4-.9-1.7 0-3.3 1-4.2 2.6-1.8 3.1-.5 7.7 1.3 10.2.9 1.2 1.9 2.6 3.2 2.5 1.3-.1 1.8-.8 3.3-.8 1.6 0 2 .8 3.4.8 1.4 0 2.3-1.3 3.1-2.5 1-1.4 1.4-2.8 1.4-2.9 0 0-2.7-1-2.7-4zM11.6 3c.7-.9 1.2-2 1-3.2-1 0-2.3.7-3 1.6-.7.8-1.3 2-1.1 3.1 1.2.1 2.3-.6 3.1-1.5z"
      />
    </Svg>
  );
}

export default function Auth() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const initialMode = useSession((s) => s.authMode);
  const skippedWelcome = useSession((s) => s.skippedWelcome);
  const invite = useSession((s) => s.invite);
  const [inviteOpen, setInviteOpen] = useState(false);
  const setProfile = useStore((s) => s.setProfile);
  const profileName = useStore((s) => s.profile.name);
  const trialDone = useStore((s) => s.profile.trialDone);

  const [mode, setMode] = useState<Mode>(initialMode);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState(profileName);
  const [code, setCode] = useState('');
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState<null | 'email' | 'google' | 'apple'>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [apple, setApple] = useState(false);
  const [google, setGoogle] = useState(googleAvailable());
  const [canReset, setCanReset] = useState(true);
  const [privacy, setPrivacy] = useState(false);
  const [agree, setAgree] = useState(false);
  const pwRef = useRef<React.ComponentRef<typeof TextInput>>(null);

  useEffect(() => {
    appleAvailable().then(setApple);
    // the server says which sign-in options are switched on
    authConfig()
      .then((c) => {
        if (!c.google) setGoogle(false);
        if (!c.apple) setApple(false);
        setCanReset(c.reset);
      })
      .catch(() => {});
  }, []);

  const go = (m: Mode) => {
    tap();
    setError(null);
    setNote(null);
    setMode(m);
  };

  const fail = (e: unknown) => {
    const code = e instanceof ApiError ? e.code : 'other';
    setError(t.authErr[code] ?? t.authErr.other);
  };

  const submit = async () => {
    if (busy) return;
    setError(null);
    setBusy('email');
    try {
      if (mode === 'signup') await signedIn(await register(email.trim(), password, name.trim(), invite, agree), name.trim());
      else if (mode === 'login') await signedIn(await login(email.trim(), password));
      else if (mode === 'forgot') {
        await forgotPassword(email.trim(), locale);
        setNote(t.authCodeSent.replace('{email}', email.trim()));
        setMode('reset');
      } else await signedIn(await resetPassword(email.trim(), code.trim(), password));
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  };

  const provider = async (which: 'google' | 'apple') => {
    if (busy) return;
    setError(null);
    if (mode === 'signup' && !agree) {
      setError(t.consentNeeded);
      return;
    }
    setBusy(which);
    try {
      const res = which === 'google' ? await signInWithGoogle() : await signInWithApple();
      if (!res) return; // cancelled
      const reply =
        which === 'google'
          ? await loginGoogle(res.idToken, res.name || name.trim() || undefined, invite, agree)
          : await loginApple(res.idToken, res.nonce, res.name || name.trim() || undefined, invite, agree);
      await signedIn(reply, res.name);
      if (reply.password_removed) {
        if (Platform.OS === 'web') globalThis.alert?.(`${t.passwordRemovedTitle}\n\n${t.passwordRemovedBody}`);
        else Alert.alert(t.passwordRemovedTitle, t.passwordRemovedBody);
      }
    } catch (e) {
      // a new account from "log in": it needs the consent box, which is on the sign-up form
      if (e instanceof ApiError && e.code === 'CONSENT_REQUIRED') {
        setMode('signup');
        setError(t.consentNeeded);
      } else fail(e);
    } finally {
      setBusy(null);
    }
  };

  const signup = mode === 'signup';
  const title =
    mode === 'signup' ? t.authSignupTitle : mode === 'login' ? t.authLoginTitle : t.authResetTitle;
  const sub = mode === 'signup' ? t.authSignupSub : mode === 'login' ? t.authLoginSub : t.authResetSub;
  const cta =
    mode === 'signup' ? t.authSignupCta : mode === 'login' ? t.authLoginCta : mode === 'forgot' ? t.authSendCode : t.authResetCta;
  const ready =
    email.includes('@') &&
    (mode === 'forgot' || password.length >= 8) &&
    (mode !== 'reset' || code.trim().length === 6) &&
    (mode !== 'signup' || agree);

  // straight from the welcome steps: one guest outfit first (the trial screen sends them back here)
  if (!trialDone && !skippedWelcome) return <Redirect href="/trial" />;

  return (
    <Screen edges={['top', 'bottom']} fieldRoom={88}>
      {skippedWelcome && (mode === 'signup' || mode === 'login') && (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t.back}
          onPress={() => {
            useSession.setState({ skippedWelcome: false, authMode: 'signup' });
            setProfile({ onboarded: false });
          }}
          hitSlop={8}
          style={styles.back}>
          <Feather name="arrow-left" size={20} color={C.text} />
        </Pressable>
      )}
      <Animated.View key={mode} entering={FadeIn.duration(250)} style={{ paddingTop: skippedWelcome ? S.md : S.xl }}>
        <Txt v="h1" accessibilityRole="header">
          {title}
        </Txt>
        <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }}>
          {sub}
        </Txt>
      </Animated.View>

      {(mode === 'signup' || mode === 'login') && (apple || google) && (
        <View style={{ gap: S.sm, marginTop: S.xl }}>
          {apple && (
            <Pressable
              accessibilityRole="button"
              onPress={() => provider('apple')}
              disabled={!!busy}
              style={({ pressed }) => [styles.provider, styles.apple, pressed && { opacity: 0.85 }]}>
              {busy === 'apple' ? <ActivityIndicator color={C.bg} /> : <AppleMark color={C.bg} />}
              <Txt v="bodySemi" color={C.bg}>
                {t.authApple}
              </Txt>
            </Pressable>
          )}
          {google && (
            <Pressable
              accessibilityRole="button"
              onPress={() => provider('google')}
              disabled={!!busy}
              style={({ pressed }) => [styles.provider, styles.google, pressed && { opacity: 0.85 }]}>
              {busy === 'google' ? <ActivityIndicator color="#1F1F1F" /> : <GoogleMark />}
              <Txt v="bodySemi" color="#1F1F1F">
                {t.authGoogle}
              </Txt>
            </Pressable>
          )}
          <View style={styles.orRow}>
            <View style={styles.orLine} />
            <Txt v="small" color={C.textFaint}>
              {t.authOr}
            </Txt>
            <View style={styles.orLine} />
          </View>
        </View>
      )}

      <View style={{ gap: S.md, marginTop: apple || google ? S.sm : S.xl }}>
        {signup && (
          <Field label={t.yourName}>
            <TextInput
              keyboardAppearance={C.scheme}
              value={name}
              onChangeText={setName}
              placeholder={t.namePlaceholder}
              accessibilityLabel={t.yourName}
              placeholderTextColor={C.textFaint}
              autoCapitalize="words"
              autoComplete="given-name"
              textContentType="givenName"
              maxLength={40}
              style={styles.input}
              returnKeyType="next"
            />
          </Field>
        )}
        <Field label={t.authEmail}>
          <TextInput
            keyboardAppearance={C.scheme}
            value={email}
            onChangeText={setEmail}
            placeholder="ornek@mail.com"
            placeholderTextColor={C.textFaint}
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="email-address"
            autoComplete="email"
            textContentType={mode === 'login' ? 'username' : 'emailAddress'}
            editable={mode !== 'reset'}
            maxLength={254}
            style={[styles.input, mode === 'reset' && { opacity: 0.6 }]}
            returnKeyType={mode === 'forgot' ? 'send' : 'next'}
            onSubmitEditing={() => (mode === 'forgot' ? submit() : pwRef.current?.focus())}
            accessibilityLabel={t.authEmail}
          />
        </Field>
        {mode === 'reset' && (
          <Field label={t.authCode}>
            <TextInput
              keyboardAppearance={C.scheme}
              value={code}
              onChangeText={(v) => setCode(v.replace(/\D/g, '').slice(0, 6))}
              placeholder="000000"
              placeholderTextColor={C.textFaint}
              keyboardType="number-pad"
              autoComplete="one-time-code"
              textContentType="oneTimeCode"
              style={[styles.input, { letterSpacing: 6, fontFamily: F.bodySemi }]}
              accessibilityLabel={t.authCode}
            />
          </Field>
        )}
        {mode !== 'forgot' && (
          <Field
            label={mode === 'reset' ? t.authNewPassword : t.authPassword}
            hint={mode === 'login' ? undefined : t.authPasswordHint}>
            <View>
              <TextInput
                keyboardAppearance={C.scheme}
                ref={pwRef}
                value={password}
                onChangeText={setPassword}
                placeholderTextColor={C.textFaint}
                secureTextEntry={!show}
                autoCapitalize="none"
                autoCorrect={false}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                textContentType={mode === 'login' ? 'password' : 'newPassword'}
                maxLength={200}
                style={[styles.input, { paddingRight: 76 }]}
                returnKeyType="go"
                onSubmitEditing={submit}
                accessibilityLabel={mode === 'reset' ? t.authNewPassword : t.authPassword}
              />
              <Pressable
                accessibilityRole="button"
                onPress={() => setShow(!show)}
                hitSlop={8}
                style={styles.showBtn}>
                <Txt v="smallSemi" color={C.textDim}>
                  {show ? t.authHide : t.authShow}
                </Txt>
              </Pressable>
            </View>
          </Field>
        )}
      </View>

      {signup &&
        (invite && !inviteOpen ? (
          <Pressable accessibilityRole="button" onPress={() => setInviteOpen(true)} style={styles.inviteOk} hitSlop={6}>
            <Feather name="gift" size={15} color={C.text} />
            <Txt v="small">
              {t.inviteCode}: <Txt v="smallSemi">{invite}</Txt>
            </Txt>
          </Pressable>
        ) : inviteOpen ? (
          <View style={{ marginTop: S.md }}>
            <Field label={t.inviteCode}>
              <TextInput
                keyboardAppearance={C.scheme}
                value={invite ?? ''}
                onChangeText={(v) => useSession.setState({ invite: v.replace(/[^a-zA-Z0-9]/g, '').toUpperCase().slice(0, 12) || null })}
                placeholder="ABC234"
                placeholderTextColor={C.textFaint}
                autoCapitalize="characters"
                autoCorrect={false}
                maxLength={12}
                autoComplete="off"
                style={[styles.input, { letterSpacing: 2 }]}
                accessibilityLabel={t.inviteCode}
              />
            </Field>
          </View>
        ) : (
          <Pressable accessibilityRole="button" onPress={() => setInviteOpen(true)} style={styles.inviteOk} hitSlop={6}>
            <Feather name="gift" size={15} color={C.textDim} />
            <Txt v="small" color={C.textDim} style={{ textDecorationLine: 'underline' }}>
              {t.inviteHave}
            </Txt>
          </Pressable>
        ))}

      {note && (
        <Txt v="small" color={C.textDim} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {note}
        </Txt>
      )}
      {error && (
        <View style={styles.error} accessibilityLiveRegion="assertive">
          <Feather name="alert-circle" size={16} color={C.danger} style={{ marginTop: 2 }} />
          <Txt v="small" color={C.danger} style={{ flex: 1 }}>
            {error}
          </Txt>
        </View>
      )}

      {signup && (
        <Pressable
          accessibilityRole="checkbox"
          accessibilityState={{ checked: agree }}
          aria-checked={agree}
          onPress={() => setAgree((v) => !v)}
          hitSlop={4}
          style={styles.consent}>
          <View style={[styles.box, agree && styles.boxOn]}>{agree && <Feather name="check" size={14} color={C.onBrand} />}</View>
          <Txt v="small" color={C.textDim} style={{ flex: 1 }}>
            {t.consentPre}
            <Txt
              v="smallSemi"
              color={C.text}
              style={{ textDecorationLine: 'underline' }}
              onPress={() => WebBrowser.openBrowserAsync(`${API_URL}/terms`)}>
              {t.consentTerms}
            </Txt>
            {t.consentMid}
            <Txt
              v="smallSemi"
              color={C.text}
              style={{ textDecorationLine: 'underline' }}
              onPress={() => WebBrowser.openBrowserAsync(`${API_URL}/kvkk`)}>
              {t.consentLink}
            </Txt>
            {t.consentText}
          </Txt>
        </Pressable>
      )}

      <Button label={cta} onPress={submit} loading={busy === 'email'} disabled={!ready || !!busy} style={{ marginTop: signup ? S.lg : S.xl }} />

      {mode === 'login' && canReset && (
        <Pressable accessibilityRole="button" onPress={() => go('forgot')} style={styles.link} hitSlop={6}>
          <Txt v="smallSemi" color={C.brandSoft}>
            {t.authForgot}
          </Txt>
        </Pressable>
      )}

      <View style={styles.switchRow}>
        {mode === 'signup' && (
          <>
            <Txt v="small" color={C.textDim}>
              {t.authHaveAccount}
            </Txt>
            <Pressable accessibilityRole="button" onPress={() => go('login')} hitSlop={8}>
              <Txt v="smallSemi" color={C.brandSoft}>
                {t.authToLogin}
              </Txt>
            </Pressable>
          </>
        )}
        {mode === 'login' && (
          <>
            <Txt v="small" color={C.textDim}>
              {t.authNoAccount}
            </Txt>
            <Pressable accessibilityRole="button" onPress={() => go('signup')} hitSlop={8}>
              <Txt v="smallSemi" color={C.brandSoft}>
                {t.authToSignup}
              </Txt>
            </Pressable>
          </>
        )}
        {(mode === 'forgot' || mode === 'reset') && (
          <Pressable accessibilityRole="button" onPress={() => go('login')} hitSlop={8}>
            <Txt v="smallSemi" color={C.brandSoft}>
              {t.authBackToLogin}
            </Txt>
          </Pressable>
        )}
      </View>

      {!signup && (
        <Pressable accessibilityRole="link" onPress={() => setPrivacy(true)} style={styles.legal}>
          <Feather name="lock" size={14} color={C.textFaint} style={{ marginTop: 2 }} />
          <Txt v="small" color={C.textFaint} style={{ flex: 1 }}>
            {t.authLegal}
          </Txt>
        </Pressable>
      )}

      <Modal visible={privacy} animationType="slide" presentationStyle="pageSheet" onRequestClose={() => setPrivacy(false)}>
        <PrivacyContent onClose={() => setPrivacy(false)} />
      </Modal>
    </Screen>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  const C = useColors();
  return (
    <View style={{ gap: 6 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
        <Txt v="smallSemi" color={C.textDim}>
          {label}
        </Txt>
        {hint && (
          <Txt v="small" color={C.textFaint}>
            {hint}
          </Txt>
        )}
      </View>
      {children}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    consent: { flexDirection: 'row', gap: S.md, alignItems: 'flex-start', marginTop: S.lg },
    box: { width: 22, height: 22, borderRadius: 6, borderWidth: 1.5, borderColor: C.textFaint, alignItems: 'center', justifyContent: 'center', marginTop: 1 },
    boxOn: { backgroundColor: C.brand, borderColor: C.brand },
    back: { width: 44, height: 44, borderRadius: 22, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center', marginTop: S.md },
    provider: {
      minHeight: BUTTON_H,
      borderRadius: R.chip,
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 10,
    },
    apple: { backgroundColor: C.text },
    google: { backgroundColor: '#FFFFFF', borderWidth: 1, borderColor: C.scheme === 'light' ? '#DADCE0' : '#FFFFFF' },
    orRow: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md },
    orLine: { flex: 1, height: 1, backgroundColor: C.line },
    input: {
      height: 52,
      paddingHorizontal: 16,
      borderRadius: R.input,
      backgroundColor: C.surface,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
      ...(Platform.OS === 'web' ? ({ outlineStyle: 'none' } as object) : null),
    },
    showBtn: { position: 'absolute', right: 14, top: 0, bottom: 0, justifyContent: 'center' },
    error: { flexDirection: 'row', gap: 8, marginTop: S.md },
    inviteOk: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: S.md, alignSelf: 'flex-start' },
    link: { alignSelf: 'center', marginTop: S.lg },
    switchRow: { flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 6, marginTop: S.lg },
    legal: { flexDirection: 'row', gap: 8, marginTop: S.xl, marginBottom: S.md },
  }),
);
