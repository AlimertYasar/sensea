import Feather from '@expo/vector-icons/Feather';
import { useState } from 'react';
import { Modal, Platform, Pressable, StyleSheet, TextInput, useWindowDimensions, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';

import { PrivacyContent } from '@/components/PrivacyContent';
import { WelcomeDemo } from '@/components/WelcomeDemo';
import { StylePicker } from '@/components/StylePicker';
import { Button, Screen, Segmented, Toggle, Txt } from '@/components/ui';
import { FITS } from '@/lib/catalog';
import { useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { ensurePermission } from '@/lib/notifications';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import type { Fit, Style } from '@/lib/types';
import { getWeather } from '@/lib/weather';

const STEPS = 4;

export default function Onboarding() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { height } = useWindowDimensions();
  const setProfile = useStore((s) => s.setProfile);
  const saved = useStore((s) => s.profile);
  const signedIn = useSession((s) => !!s.token);
  const [step, setStep] = useState(0);
  const [styles_, setStyles] = useState<Style[]>(saved.styles?.length ? saved.styles : ['casual']);
  const [fit, setFit] = useState<Fit>(saved.fit ?? 'unisex');
  const [name, setName] = useState(saved.name ?? '');
  const [weather, setWeather] = useState(saved.useWeather);
  const [askedLocation, setAskedLocation] = useState(false);
  const [reminder, setReminder] = useState(saved.reminderOn);
  const [note, setNote] = useState<string | null>(null);
  const [showPrivacy, setShowPrivacy] = useState(false);

  const go = (n: number) => {
    setNote(null);
    setStep(n);
  };

  const finish = async () => {
    track('onboarding_done');
    // Weather is on by default; location is asked when they ask for their first outfit, not here.
    useSession.setState({ authMode: 'signup', skippedWelcome: false });
    setProfile({
      styles: styles_,
      style: styles_[0],
      fit,
      name: name.trim(),
      useWeather: weather,
      ...(askedLocation ? { locationAsked: true } : {}),
      reminderOn: reminder,
      onboarded: true,
    });
  };

  const toggleWeather = async (on: boolean) => {
    setNote(null);
    if (!on) return setWeather(false);
    const w = await getWeather(true);
    setAskedLocation(true);
    setWeather(!!w);
    if (!w) setNote(t.weatherDenied);
  };

  const toggleReminder = async (on: boolean) => {
    setNote(null);
    if (!on) return setReminder(false);
    const ok = await ensurePermission();
    setReminder(ok);
    if (!ok) setNote(t.notifDenied);
  };

  const compact = height < 720; // iPhone SE and other short screens
  const last = step === STEPS - 1;

  const footer = (
    <View style={{ gap: S.sm }}>
      <View style={styles.footerRow}>
        {step > 0 && (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t.back}
            onPress={() => go(step - 1)}
            hitSlop={8}
            style={({ pressed }) => [styles.back, pressed && { opacity: 0.7 }]}>
            <Feather name="arrow-left" size={20} color={C.text} />
          </Pressable>
        )}
        <Button
          label={last ? t.start : t.next}
          onPress={() => (last ? finish() : go(step + 1))}
          style={{ flex: 1 }}
        />
      </View>
      {step === 0 && !signedIn && (
        <Pressable
          accessibilityRole="button"
          onPress={() => {
            // returning user on a new device: their saved profile comes back after signing in
            useSession.setState({ authMode: 'login', skippedWelcome: true });
            setProfile({ onboarded: true });
          }}
          hitSlop={6}
          style={{ alignSelf: 'center', paddingVertical: 4 }}>
          <Txt v="smallSemi" color={C.brandSoft}>
            {t.haveAccount}
          </Txt>
        </Pressable>
      )}
    </View>
  );

  return (
    <Screen edges={['top', 'bottom']} footer={footer}>
      <View style={styles.topRow}>
        <View style={[styles.dots, { flex: 1 }]} accessibilityLabel={`${step + 1}/${STEPS}`}>
        {Array.from({ length: STEPS }, (_, i) => (
          <View key={i} style={[styles.dot, i <= step && styles.dotDone, i === step && styles.dotOn]} />
        ))}
        </View>
        <View style={styles.lang} accessibilityRole="tablist">
          {(['tr', 'en'] as const).map((l) => (
            <Pressable
              key={l}
              accessibilityRole="tab"
              accessibilityState={{ selected: locale === l }}
              accessibilityLabel={l === 'tr' ? 'Türkçe' : 'English'}
              hitSlop={6}
              onPress={() => setProfile({ locale: l })}
              style={[styles.langItem, locale === l && styles.langOn]}>
              <Txt v="smallSemi" color={locale === l ? C.text : C.textFaint}>
                {l.toUpperCase()}
              </Txt>
            </Pressable>
          ))}
        </View>
      </View>

      {step === 0 && (
        <Animated.View entering={FadeIn.duration(500)}>
          <Txt v="hero" style={[styles.hero, compact && { fontSize: 34, lineHeight: 38 }]}>
            {t.obTitle1}
          </Txt>
          <Txt v="body" color={C.textDim} style={{ marginTop: S.sm, marginBottom: S.lg }}>
            {t.obBody1}
          </Txt>
          <WelcomeDemo compact={compact} />
          <Txt v="smallSemi" color={C.textFaint} style={styles.howTitle}>
            {t.obHowTitle.toLocaleUpperCase()}
          </Txt>
          <View style={{ gap: S.md }}>
            {t.obHow.map(([title, body], i) => (
              <View key={title} style={styles.howRow}>
                <View style={styles.howNum}>
                  <Txt v="smallSemi">{i + 1}</Txt>
                </View>
                <View style={{ flex: 1 }}>
                  <Txt v="bodySemi">{title}</Txt>
                  <Txt v="small" color={C.textDim}>
                    {body}
                  </Txt>
                </View>
              </View>
            ))}
          </View>
        </Animated.View>
      )}

      {step === 1 && (
        <Animated.View entering={FadeIn.duration(350)}>
          <Txt v="h1" style={{ marginTop: S.xl }}>
            {t.obTitle2}
          </Txt>
          <Txt v="body" color={C.textDim} style={{ marginTop: S.sm, marginBottom: S.xl }}>
            {t.obBody2}
          </Txt>
          <StylePicker value={styles_} onChange={setStyles} />
        </Animated.View>
      )}

      {step === 2 && (
        <Animated.View entering={FadeIn.duration(350)}>
          <Txt v="h1" style={{ marginTop: S.xl }}>
            {t.obTitle3}
          </Txt>
          <Txt v="body" color={C.textDim} style={{ marginTop: S.sm, marginBottom: S.lg }}>
            {t.obBody3}
          </Txt>
          <Segmented options={FITS.map((f) => ({ key: f, label: t.fit[f] }))} value={fit} onChange={setFit} />
          <Txt v="smallSemi" color={C.textDim} style={{ marginTop: S.xl, marginBottom: S.sm }}>
            {t.yourName}
          </Txt>
          <TextInput
            value={name}
            onChangeText={setName}
            placeholder={t.namePlaceholder}
            placeholderTextColor={C.textFaint}
            maxLength={30}
            autoCapitalize="words"
            autoComplete="given-name"
            textContentType="givenName"
            style={styles.input}
            returnKeyType="next"
            onSubmitEditing={() => go(3)}
            accessibilityLabel={t.yourName}
          />
        </Animated.View>
      )}

      {step === 3 && (
        <Animated.View entering={FadeIn.duration(350)}>
          <Txt v="h1" style={{ marginTop: S.xl }}>
            {name.trim() ? `${t.obNameHello.replace('{name}', name.trim())}. ` : ''}
            {t.obTitle4}
          </Txt>
          <Txt v="body" color={C.textDim} style={{ marginTop: S.sm, marginBottom: S.lg }}>
            {t.obBody4}
          </Txt>

          <View style={styles.card}>
            <View style={styles.row}>
              <Feather name="cloud" size={20} color={C.textDim} style={{ marginTop: 2 }} />
              <View style={{ flex: 1 }}>
                <Txt v="bodySemi">{t.useWeather}</Txt>
                <Txt v="small" color={C.textDim}>
                  {t.useWeatherHint}
                </Txt>
              </View>
              <Toggle value={weather} onChange={toggleWeather} label={t.useWeather} />
            </View>
            {Platform.OS !== 'web' && (
              <>
                <View style={styles.divider} />
                <View style={styles.row}>
                  <Feather name="bell" size={20} color={C.textDim} style={{ marginTop: 2 }} />
                  <View style={{ flex: 1 }}>
                    <Txt v="bodySemi">{t.reminderMorning}</Txt>
                    <Txt v="small" color={C.textDim}>
                      {t.reminderMorningHint}
                    </Txt>
                  </View>
                  <Toggle value={reminder} onChange={toggleReminder} label={t.reminderMorning} />
                </View>
              </>
            )}
          </View>
          {note && (
            <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
              {note}
            </Txt>
          )}

          <View style={styles.privacy}>
            <Feather name="lock" size={16} color={C.textFaint} style={{ marginTop: 2 }} />
            <View style={{ flex: 1, gap: 4 }}>
              <Txt v="small" color={C.textDim}>
                {t.privacyNote}
              </Txt>
              <Pressable accessibilityRole="link" onPress={() => setShowPrivacy(true)} hitSlop={6}>
                <Txt v="smallSemi" color={C.brandSoft} style={{ textDecorationLine: 'underline' }}>
                  {t.obPrivacyLink}
                </Txt>
              </Pressable>
            </View>
          </View>
        </Animated.View>
      )}

      <Modal
        visible={showPrivacy}
        animationType="slide"
        presentationStyle="pageSheet"
        onRequestClose={() => setShowPrivacy(false)}>
        <PrivacyContent onClose={() => setShowPrivacy(false)} />
      </Modal>
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    topRow: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md },
    dots: { flexDirection: 'row', gap: 6 },
    lang: { flexDirection: 'row', backgroundColor: C.surface, borderRadius: R.chip, padding: 3 },
    langItem: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: R.chip },
    langOn: { backgroundColor: C.surfaceHigh },
    dot: { flex: 1, height: 4, borderRadius: 2, backgroundColor: C.line },
    dotDone: { backgroundColor: C.brandSoft, opacity: 0.45 },
    dotOn: { opacity: 1 },
    hero: { marginTop: S.lg, fontSize: 40, lineHeight: 44 },
    howTitle: { marginTop: S.xl, marginBottom: S.md, letterSpacing: 1.2 },
    howRow: { flexDirection: 'row', gap: S.md, alignItems: 'flex-start' },
    howNum: {
      width: 28,
      height: 28,
      borderRadius: 14,
      borderWidth: 1,
      borderColor: C.line,
      alignItems: 'center',
      justifyContent: 'center',
      marginTop: 1,
    },
    input: {
      height: 52,
      paddingHorizontal: 16,
      borderRadius: R.input,
      backgroundColor: C.surface,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
    },
    card: { backgroundColor: C.surface, borderRadius: R.card, padding: S.lg },
    row: { flexDirection: 'row', gap: S.md, alignItems: 'flex-start' },
    divider: { height: 1, backgroundColor: C.line, marginVertical: S.lg },
    privacy: { flexDirection: 'row', gap: 10, marginTop: S.xl },
    footerRow: { flexDirection: 'row', gap: S.sm, alignItems: 'center' },
    back: {
      width: 56,
      height: 56,
      borderRadius: R.chip,
      borderWidth: 1.5,
      borderColor: C.line,
      alignItems: 'center',
      justifyContent: 'center',
    },
  }),
);
