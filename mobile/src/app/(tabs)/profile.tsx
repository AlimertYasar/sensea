import Feather from '@expo/vector-icons/Feather';
import Constants from 'expo-constants';
import { router } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useMemo, useState } from 'react';
import { Platform, StyleSheet, View } from 'react-native';

import { InviteBand } from '@/components/InviteBand';
import { ProfileScreen } from '@/components/ProfileHero';
import { RightsPanel } from '@/components/RightsPanel';
import { Group, Row } from '@/components/settings';
import { StyleShots } from '@/components/StyleShots';
import { Segmented, Toggle, Txt, useLargeText } from '@/components/ui';
import { VerifyEmail } from '@/components/VerifyEmail';
import { API_URL } from '@/lib/api';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { feltLately } from '@/lib/profileLight';
import { useRights } from '@/lib/rightsStore';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { S, makeStyles, useColors } from '@/lib/theme';
import type { FitPref, Locale } from '@/lib/types';
import { useNow } from '@/lib/useNow';
import { askLocation } from '@/lib/weather';

/** "Erkek, normal" / "Kadın, üst dar, alt bol": the clothing section and the cut, as far as they were chosen. */
function useStyleSummary(cut: FitPref) {
  const t = useT();
  const locale = useLocale();
  const fit = useStore((s) => s.profile.fit);
  const word = (c: NonNullable<FitPref['top']>) => t.cut[c].toLocaleLowerCase(locale);
  const cuts =
    cut.top && cut.top === cut.bottom
      ? [word(cut.top)]
      : [cut.top && fmt(t.cutTopOnly, { cut: word(cut.top) }), cut.bottom && fmt(t.cutBottomOnly, { cut: word(cut.bottom) })];
  const parts = [fit !== 'unisex' && t.fit[fit], ...cuts].filter(Boolean);
  return parts.length ? parts.join(', ') : undefined;
}

export default function Profile() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const profile = useStore((s) => s.profile);
  const setProfile = useStore((s) => s.setProfile);
  const entries = useStore((s) => s.entries);
  const account = useSession((s) => s.account);
  const discoverOpen = useDiscoverOpen();
  const { panel, inviteOffer } = useRights();
  const pointsOn = useStore((s) => s.pointsOn);
  const now = useNow();
  const light = useMemo(() => feltLately(entries, now), [entries, now]);
  const [verifying, setVerifying] = useState(false);
  const [weatherNote, setWeatherNote] = useState(false);
  const [langOpen, setLangOpen] = useState(false);

  const name = profile.name || account?.name || t.profileTitle;
  const styleSummary = useStyleSummary(profile.fitPref);
  const avoided = { c: profile.avoidColors.length, p: profile.avoidTypes.length };
  const reminders = profile.reminderOn
    ? `${String(profile.reminderHour).padStart(2, '0')}:${String(profile.reminderMinute).padStart(2, '0')}`
    : profile.weeklyOn
      ? t.reminderWeekly
      : t.remindersOff;
  const language = profile.locale === 'tr' ? 'Türkçe' : profile.locale === 'en' ? 'English' : t.auto;

  const toggleWeather = async (on: boolean) => {
    setWeatherNote(false);
    if (!on) return setProfile({ useWeather: false });
    const allowed = await askLocation();
    setProfile({ useWeather: allowed, locationAsked: true });
    if (!allowed) setWeatherNote(true);
  };

  return (
    <ProfileScreen name={name} light={light}>
      <RightsPanel panel={panel} />
      <InviteBand offer={inviteOffer} points={pointsOn} />

      <Txt v="h2" accessibilityRole="header" style={styles.look}>
        {t.secLook}
      </Txt>
      <StyleShots />
      <Group>
        <Row label={t.styleAndFit} value={styleSummary} onPress={() => router.push('/settings/style')} />
        <Row label={t.avoidRow} value={avoided.c + avoided.p ? fmt(t.avoidCount, avoided) : t.avoidNone} onPress={() => router.push('/settings/avoid')} />
        <Row
          label={t.weatherRow}
          hint={weatherNote ? t.weatherDenied : undefined}
          right={<Toggle value={profile.useWeather} onChange={toggleWeather} label={t.weatherRow} />}
        />
      </Group>

      <Group title={t.secApp}>
        <View style={[styles.appearance, large && styles.stacked]}>
          <Txt v="body" style={large ? null : { flex: 1 }}>
            {t.appearance}
          </Txt>
          <View style={large ? null : styles.modes}>
            <Segmented<'dark' | 'light' | 'system'>
              options={[
                { key: 'system', label: t.themeSystem },
                { key: 'light', label: t.themeLight },
                { key: 'dark', label: t.themeDark },
              ]}
              value={profile.appearance}
              onChange={(appearance) => setProfile({ appearance })}
            />
          </View>
        </View>
        {Platform.OS !== 'web' && <Row label={t.remindersTitle} value={reminders} onPress={() => router.push('/settings/reminders')} />}
        <View>
          <Row
            label={t.language}
            value={language}
            chevron={false}
            right={<Feather name={langOpen ? 'chevron-up' : 'chevron-down'} size={18} color={C.textFaint} />}
            onPress={() => setLangOpen(!langOpen)}
          />
          {langOpen && (
            <View style={styles.languages}>
              <Segmented<'auto' | Locale>
                options={[
                  { key: 'auto', label: t.auto },
                  { key: 'tr', label: 'Türkçe' },
                  { key: 'en', label: 'English' },
                ]}
                value={profile.locale ?? 'auto'}
                onChange={(k) => {
                  setProfile({ locale: k === 'auto' ? null : k });
                  setLangOpen(false);
                }}
              />
            </View>
          )}
        </View>
      </Group>

      <Group title={t.secYou}>
        {(account?.verify_email || verifying) && <Row label={t.verifyRow} onPress={() => setVerifying(true)} />}
        <Row label={t.accountScreenTitle} onPress={() => router.push('/settings/account')} />
        {discoverOpen && <Row label={t.myShares} onPress={() => router.push('/discover/mine')} />}
      </Group>

      <Group title={t.secSupport}>
        <Row label={t.helpRow} onPress={() => router.push('/settings/help')} />
        <Row label={t.terms} onPress={() => WebBrowser.openBrowserAsync(`${API_URL}/terms`)} />
        <Row label={t.privacy} onPress={() => router.push('/privacy')} />
      </Group>

      <Txt v="small" color={C.muted} style={styles.version}>
        Sensea {Constants.expoConfig?.version ?? ''}
      </Txt>
      {verifying && <VerifyEmail onClose={() => setVerifying(false)} />}
    </ProfileScreen>
  );
}

const useStyles = makeStyles(() =>
  StyleSheet.create({
    look: { marginTop: 28, marginBottom: 14 },
    appearance: { flexDirection: 'row', alignItems: 'center', gap: S.lg, minHeight: 60, paddingVertical: S.sm },
    stacked: { flexDirection: 'column', alignItems: 'stretch', gap: S.sm },
    modes: { width: 234 },
    languages: { paddingTop: S.xs, paddingBottom: S.md },
    version: { marginTop: 28, textAlign: 'center' },
  }),
);
