// Guest trial: after the welcome steps, one sentence → one outfit in drawing mode, before any account.
// The server decides eligibility (one a day per device and network); the outfit is saved as a journal entry
// and moves to the account with the first sync after sign-up.
import { Redirect, router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, TextInput, View } from 'react-native';

import { DeviceNote } from '@/components/DeviceNote';
import { DyeLoader } from '@/components/DyeLoader';
import { MoodSwatch } from '@/components/MoodSwatch';
import { OutfitBoard } from '@/components/OutfitBoard';
import { Button, Screen, Txt } from '@/components/ui';
import { ApiError, trialStatus, tryOutfit } from '@/lib/api';
import { needAi } from '@/lib/askAi';
import { AI_VERSION } from '@/lib/consent';
import { useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { styleRequest } from '@/lib/prefs';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, rimOf, useColors } from '@/lib/theme';
import { wornOrder } from '@/lib/tray';
import { outfitWeather } from '@/lib/weather';

const MAX = 200;

export default function Trial() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const skipped = useSession((s) => s.skippedWelcome);
  const done = useStore((s) => s.profile.trialDone);
  const pointsOn = useStore((s) => s.pointsOn);
  const entry = useStore((s) => s.entries.find((e) => e.trial));
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [blocked, setBlocked] = useState<string | null>(null);

  useEffect(() => {
    if (skipped || done || entry) return;
    track('trial_view');
    const { installId } = useStore.getState();
    trialStatus(installId)
      .then((r) => !r.eligible && setBlocked(r.refused ? t.trialRefused : t.trialUsed))
      .catch(() => {}); // offline or asleep: the button will tell
  }, [skipped, done, entry, t.trialUsed, t.trialRefused]);

  if (skipped || (done && !entry)) return <Redirect href="/auth" />;

  const toAuth = (mode: 'signup' | 'login') => {
    useStore.getState().setProfile({ trialDone: true });
    useSession.setState({ authMode: mode });
    router.replace('/auth');
  };

  const skip = () => {
    track('trial_skip');
    toAuth('signup');
  };

  const submit = async () => {
    const clean = text.trim();
    if (busy || !clean) return;
    if (!(await needAi('outfit'))) return; // no permission, no outfit
    setBusy(true);
    setBlocked(null);
    try {
      const { profile, installId, addEntry } = useStore.getState();
      const weather = await outfitWeather();
      const { style, styles, style_weights, fit_pref, coverage } = styleRequest(profile);
      const rec = await tryOutfit(
        { text: clean, style, styles, style_weights, fit_pref, coverage, fit: profile.fit, locale, ...(weather ? { weather } : {}) },
        installId,
        AI_VERSION,
      );
      addEntry({
        id: rec.id,
        createdAt: Date.now(),
        text: clean,
        occasion: 'everyday',
        style: profile.style,
        weather: weather ?? undefined,
        rec,
        favorite: null,
        mode: 'drawing',
        trial: true,
      });
      track('trial_outfit');
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      setBlocked(code === 'TRIAL_REFUSED' ? t.trialRefused : code === 'trial_used' ? t.trialUsed : code === 'paused' ? t.trialPaused : code === 'network' ? t.errNetwork : t.errGeneric);
    } finally {
      setBusy(false);
    }
  };

  if (entry) {
    const outfit = entry.rec.outfits[0];
    return (
      <Screen edges={['top', 'bottom']} footer={<Button label={t.trialCreate} onPress={() => toAuth('signup')} />}>
        <MoodSwatch emotions={entry.rec.emotions} height={10} radius={5} style={{ marginTop: S.lg }} />
        <Txt v="body" color={C.textDim} style={{ marginTop: S.lg }}>
          {entry.rec.mood_summary}
        </Txt>
        <Txt v="h1" accessibilityRole="header" style={{ marginTop: S.md }}>
          {outfit.title}
        </Txt>
        <View style={{ marginTop: S.lg }}>
          <OutfitBoard outfit={outfit} />
        </View>
        <View style={{ marginTop: S.lg, gap: 6 }}>
          {wornOrder(outfit.items).map((it, i) => (
            <View key={i} style={styles.piece}>
              <View style={[styles.dot, { backgroundColor: it.color_hex }, rimOf(C, it.color_hex)]} />
              <Txt v="body" style={{ flex: 1 }} numberOfLines={1}>
                {it.name}
              </Txt>
              <Txt v="small" color={C.textDim}>
                {it.color_name}
              </Txt>
            </View>
          ))}
        </View>
        <Txt v="small" color={C.textDim} style={{ marginTop: S.lg }}>
          {outfit.why}
        </Txt>
        <View style={styles.cta}>
          <Txt v="bodySemi">{pointsOn ? t.trialSignupPoints : t.trialSignup}</Txt>
          <Pressable accessibilityRole="button" onPress={() => toAuth('login')} style={{ minHeight: 44, justifyContent: 'center', marginVertical: -12 }}>
            <Txt v="smallSemi" color={C.brandSoft}>
              {t.trialLogin}
            </Txt>
          </Pressable>
        </View>
      </Screen>
    );
  }

  return (
    <Screen
      edges={['top', 'bottom']}
      overlay={busy ? <DyeLoader /> : null}
      footer={
        blocked ? (
          <Button label={t.trialCreate} onPress={() => toAuth('signup')} />
        ) : (
          <>
            <Button label={t.trialCta} onPress={submit} loading={busy} disabled={!text.trim()} />
            <Button label={t.quizLater} kind="ghost" onPress={skip} disabled={busy} style={{ marginTop: S.sm }} />
          </>
        )
      }>
      <Txt v="smallSemi" color={C.textDim} style={{ marginTop: S.xl }}>
        {t.trialKicker}
      </Txt>
      <Txt v="h1" accessibilityRole="header" style={{ marginTop: S.sm }}>
        {t.trialTitle}
      </Txt>
      <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }}>
        {t.trialHint}
      </Txt>
      <TextInput
        keyboardAppearance={C.scheme}
        value={text}
        onChangeText={(v) => setText(v.replace(/\n/g, ' ').slice(0, MAX))}
        placeholder={t.trialPlaceholder}
        placeholderTextColor={C.textFaint}
        maxLength={MAX}
        autoComplete="off" // free text: no saved name or address here
        returnKeyType="go"
        onSubmitEditing={submit}
        accessibilityLabel={t.trialTitle}
        style={styles.input}
      />
      {blocked && (
        <Txt v="small" color={C.textDim} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {blocked}
        </Txt>
      )}
      <Pressable accessibilityRole="button" onPress={() => toAuth('login')} style={styles.login}>
        <Txt v="smallSemi" color={C.brandSoft}>
          {t.trialLogin}
        </Txt>
      </Pressable>
      <DeviceNote />
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    input: {
      marginTop: S.xl,
      minHeight: 56,
      paddingHorizontal: 16,
      borderRadius: R.input,
      borderWidth: 1,
      borderColor: C.line,
      backgroundColor: C.surface,
      color: C.text,
      fontFamily: F.body,
      fontSize: 17,
    },
    login: { alignSelf: 'center', minHeight: 44, justifyContent: 'center', marginTop: S.xl - 6 },
    piece: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 32 },
    dot: { width: 14, height: 14, borderRadius: 7 },
    cta: { marginTop: S.xl, padding: S.lg, gap: S.md, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface },
  }),
);
