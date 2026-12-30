// Guest trial: after the welcome steps, one sentence → one outfit in drawing mode, before any account.
// The server decides eligibility (one a day per device and network); the outfit is saved as a journal entry
// and moves to the account with the first sync after sign-up.
import { Redirect, router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, TextInput, View } from 'react-native';

import { DyeLoader } from '@/components/DyeLoader';
import { FeelingPicker } from '@/components/FeelingPicker';
import { MoodSwatch } from '@/components/MoodSwatch';
import { OutfitBoard } from '@/components/OutfitBoard';
import { Button, Screen, Txt } from '@/components/ui';
import { ApiError, trialStatus, tryOutfit } from '@/lib/api';
import { needAi, useAi } from '@/lib/askAi';
import { AI_VERSION } from '@/lib/consent';
import { useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { styleRequest } from '@/lib/prefs';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, rimOf, useColors } from '@/lib/theme';
import { wornOrder } from '@/lib/tray';
import type { EmotionKey } from '@/lib/types';
import { outfitWeather } from '@/lib/weather';

const MAX = 200;

export default function Trial() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const skipped = useSession((s) => s.skippedWelcome);
  const done = useStore((s) => s.profile.trialDone);
  const entry = useStore((s) => s.entries.find((e) => e.trial));
  const [text, setText] = useState('');
  const ai = useAi();
  const byHand = ai === 'off'; // no AI: feelings are picked by hand
  const [picked, setPicked] = useState<EmotionKey[]>([]);
  const [busy, setBusy] = useState(false);
  const [blocked, setBlocked] = useState<string | null>(null);

  useEffect(() => {
    if (skipped || done || entry) return;
    track('trial_view');
    const { installId } = useStore.getState();
    trialStatus(installId)
      .then((r) => !r.eligible && setBlocked(t.trialUsed))
      .catch(() => {}); // offline or asleep: the button will tell
  }, [skipped, done, entry, t.trialUsed]);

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
    if (busy || !(byHand ? picked.length : clean)) return;
    if (ai === 'ask' && !(await needAi('outfit'))) return; // the feelings to pick from are here now
    setBusy(true);
    setBlocked(null);
    try {
      const { profile, installId, addEntry } = useStore.getState();
      const weather = await outfitWeather();
      // the age range stays on the phone until there is an account
      const { style, styles, style_weights, fit_pref, coverage } = styleRequest(profile);
      const rec = await tryOutfit(
        { text: clean, ...(byHand ? { emotions: picked } : {}), style, styles, style_weights, fit_pref, coverage, fit: profile.fit, locale, ...(weather ? { weather } : {}) },
        installId,
        byHand ? undefined : AI_VERSION,
      );
      addEntry({
        id: rec.id,
        createdAt: Date.now(),
        text: clean,
        ...(byHand ? { picked } : {}),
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
      setBlocked(code === 'trial_used' ? t.trialUsed : code === 'paused' ? t.trialPaused : code === 'network' ? t.errNetwork : t.errGeneric);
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
        {entry.rec.without_ai && !!entry.picked?.length && (
          <Txt v="small" color={C.muted} style={{ marginTop: S.lg }} testID="without-ai">
            {t.madeWithoutAi}
          </Txt>
        )}
        <Txt v="small" color={C.textDim} style={{ marginTop: S.lg }}>
          {outfit.why}
        </Txt>
        <View style={styles.cta}>
          <Txt v="bodySemi">{t.trialSignup}</Txt>
          <Pressable accessibilityRole="button" onPress={() => toAuth('login')} hitSlop={6}>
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
            <Button label={t.trialCta} onPress={submit} loading={busy} disabled={byHand ? !picked.length : !text.trim()} />
            <Button label={t.quizLater} kind="ghost" onPress={skip} disabled={busy} style={{ marginTop: S.sm }} />
          </>
        )
      }>
      <Txt v="smallSemi" color={C.textDim} style={{ marginTop: S.xl }}>
        {t.trialKicker}
      </Txt>
      <Txt v="h1" accessibilityRole="header" style={{ marginTop: S.sm }}>
        {byHand ? t.homeTitle : t.trialTitle}
      </Txt>
      <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }}>
        {byHand ? t.pickFeelings : t.trialHint}
      </Txt>
      {byHand && (
        <View style={{ marginTop: S.lg }}>
          <FeelingPicker value={picked} onChange={setPicked} />
        </View>
      )}
      <TextInput
        keyboardAppearance={C.scheme}
        value={text}
        onChangeText={(v) => setText(v.replace(/\n/g, ' ').slice(0, MAX))}
        placeholder={byHand ? t.pickNote : t.trialPlaceholder}
        placeholderTextColor={C.textFaint}
        maxLength={MAX}
        autoComplete="off" // free text: no saved name or address here
        returnKeyType="go"
        onSubmitEditing={submit}
        accessibilityLabel={byHand ? t.pickNote : t.trialTitle}
        style={styles.input}
      />
      {blocked && (
        <Txt v="small" color={C.textDim} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {blocked}
        </Txt>
      )}
      <Pressable accessibilityRole="button" onPress={() => toAuth('login')} hitSlop={6} style={styles.login}>
        <Txt v="smallSemi" color={C.brandSoft}>
          {t.trialLogin}
        </Txt>
      </Pressable>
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
    login: { alignSelf: 'center', marginTop: S.xl, paddingVertical: 6 },
    piece: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 32 },
    dot: { width: 14, height: 14, borderRadius: 7 },
    cta: { marginTop: S.xl, padding: S.lg, gap: S.md, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface },
  }),
);
