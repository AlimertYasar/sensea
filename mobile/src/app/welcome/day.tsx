import Feather from '@expo/vector-icons/Feather';
import { Redirect } from 'expo-router';
import { useState } from 'react';
import { Modal, Platform, Pressable, StyleSheet, TextInput, View } from 'react-native';

import { PrivacyContent } from '@/components/PrivacyContent';
import { Button, Panel, Toggle, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { ensurePermission } from '@/lib/notifications';
import { goBack } from '@/lib/openTab';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import { askLocation } from '@/lib/weather';

/** The last step before the account: name, weather and the morning reminder. */
export default function WelcomeDay() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const setProfile = useStore((s) => s.setProfile);
  const onboarded = useStore((s) => s.profile.onboarded);
  const signedIn = useSession((s) => !!s.token);
  const [saved] = useState(() => useStore.getState().profile);
  const [name, setName] = useState(saved.name ?? '');
  const [weather, setWeather] = useState(saved.useWeather);
  const [askedLocation, setAskedLocation] = useState(false);
  const [reminder, setReminder] = useState(saved.reminderOn);
  const [note, setNote] = useState<string | null>(null);
  const [showPrivacy, setShowPrivacy] = useState(false);

  // signed in on a new device: these screens stay open, so nothing else leads on (otherwise the root layout shows the sign-in)
  if (onboarded && signedIn) return <Redirect href="/" />;

  const finish = () => {
    track('onboarding_done');
    // Weather is on by default; location is asked when they ask for their first outfit, not here.
    useSession.setState({ authMode: 'signup', skippedWelcome: false });
    setProfile({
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
    const allowed = await askLocation();
    setAskedLocation(true);
    setWeather(allowed);
    if (!allowed) setNote(t.weatherDenied);
  };

  const toggleReminder = async (on: boolean) => {
    setNote(null);
    if (!on) return setReminder(false);
    const ok = await ensurePermission();
    setReminder(ok);
    if (!ok) setNote(t.notifDenied);
  };

  return (
    <WelcomeFrame
      step={4}
      switches
      onBack={() => goBack('/welcome/cut')}
      title={t.obTitle4}
      hint={t.obBody4}
      footer={<Button label={t.start} onPress={finish} />}>
      <Panel style={{ marginBottom: S.md }}>
        <Txt v="bodySemi" style={{ marginBottom: S.sm }}>
          {t.yourName}
        </Txt>
        <TextInput
          keyboardAppearance={C.scheme}
          value={name}
          onChangeText={setName}
          placeholder={t.namePlaceholder}
          placeholderTextColor={C.textFaint}
          maxLength={30}
          autoCapitalize="words"
          autoComplete="given-name"
          textContentType="givenName"
          style={styles.input}
          returnKeyType="done"
          accessibilityLabel={t.yourName}
        />
      </Panel>
      <Panel>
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
      </Panel>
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

      <Modal visible={showPrivacy} animationType="slide" presentationStyle="pageSheet" onRequestClose={() => setShowPrivacy(false)} aria-label={t.privacy}>
        <PrivacyContent onClose={() => setShowPrivacy(false)} />
      </Modal>
    </WelcomeFrame>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    input: {
      height: 52,
      paddingHorizontal: 16,
      borderRadius: R.input,
      borderWidth: 1,
      borderColor: C.rule,
      backgroundColor: C.paper,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
    },
    row: { flexDirection: 'row', gap: S.md, alignItems: 'flex-start' },
    divider: { height: 1, backgroundColor: C.line, marginVertical: S.lg },
    privacy: { flexDirection: 'row', gap: 10, marginTop: S.lg },
  }),
);
